"""Build the real Av. Rebouças study network from the OpenStreetMap download, end to end.

    python scripts/prepare_real.py        (needs real_net/reboucas_bbox.osm.xml)

Steps: OSM -> SUMO network (one signal plan per intersection) -> median bus lanes from the
busway:left tags -> keep 250 m around the corridor -> trace the corridor both ways ->
bus stops moved onto the bus lane -> list of corridor signals.
"""
import os, sys, json, math, subprocess, xml.etree.ElementTree as ET
import sumo, sumolib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSM = next(p for p in [os.path.join(ROOT, "real_net", "reboucas_bbox.osm.xml"), os.path.join(os.path.dirname(ROOT), "real_net", "reboucas_bbox.osm.xml"), os.path.join(ROOT, "reboucas_bbox.osm.xml")] if os.path.exists(p))
TYPES = os.path.join(sumo.SUMO_HOME, "data", "typemap", "osmNetconvert.typ.xml")
P = lambda f: os.path.join(ROOT, f)

def run(cmd): subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)

# 1. network: junctions joined, but every signalised junction keeps its own plan (no --tls.join)
run(["netconvert", "--osm-files", OSM, "--type-files", TYPES, "--geometry.remove", "--ramps.guess", "--junctions.join",
     "--tls.guess-signals", "--tls.discard-simple", "--tls.default-type", "static", "--tls.layout", "opposites",
     "--tls.join", "--tls.join-dist", os.environ.get("TLS_JOIN_DIST", "30"),
     "--sidewalks.guess", "--crossings.guess", "--output.street-names", "--no-warnings",
     "--ptstop-output", P("stops_osm.add.xml"), "-o", P("full.net.xml")])

# 2. Rebouças ways and their median bus lanes
ways = {}
for ev, el in ET.iterparse(OSM):
    if el.tag == "way":
        tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
        if "highway" in tags and tags.get("name", "").lower().startswith("avenida rebou"): ways[el.get("id")] = tags
        el.clear()
base = lambda eid: eid.lstrip("-").split("#")[0]
net = sumolib.net.readNet(P("full.net.xml"))
patch = []
for e in net.getEdges():
    t = ways.get(base(e.getID()))
    if t and (t.get("busway:left") == "lane" or t.get("lanes:bus") == "1") and e.allows("passenger"):
        veh = [l for l in e.getLanes() if l.allows("passenger")]
        if len(veh) >= 2: patch.append(f'  <edge id="{e.getID()}"><lane index="{veh[-1].getIndex()}" allow="bus"/></edge>')
open(P("buslanes.edg.xml"), "w").write("<edges>\n" + "\n".join(patch) + "\n</edges>\n")
run(["netconvert", "-s", P("full.net.xml"), "-e", P("buslanes.edg.xml"), "--no-warnings", "-o", P("full_bus.net.xml")])

# 3. trace the corridor in both directions along the main carriageways
net = sumolib.net.readNet(P("full_bus.net.xml"))
reb = {e.getID(): e for e in net.getEdges() if base(e.getID()) in ways and e.allows("passenger")}
pts = [c for e in reb.values() for c in e.getShape()]
mx = sum(p[0] for p in pts) / len(pts); my = sum(p[1] for p in pts) / len(pts)
sxx = sum((p[0] - mx) ** 2 for p in pts); syy = sum((p[1] - my) ** 2 for p in pts); sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
ang = 0.5 * math.atan2(2 * sxy, sxx - syy); ux, uy = math.cos(ang), math.sin(ang)
proj = lambda p: (p[0] - mx) * ux + (p[1] - my) * uy
prim = [e for e in reb.values() if e.getType().endswith("primary")]
cor = {}
for d in (1, -1):
    cand = [e for e in prim if d * (proj(e.getShape()[-1]) - proj(e.getShape()[0])) > 0]
    s = min(cand, key=lambda e: d * proj(e.getShape()[0])); t = max(cand, key=lambda e: d * proj(e.getShape()[-1]))
    path, _ = net.getShortestPath(s, t, vClass="passenger")
    cor[str(d)] = {"edges": [e.getID() for e in path]}

# 4. keep everything within 250 m of the corridor
shape = [p for d in cor for eid in cor[d]["edges"] for p in net.getEdge(eid).getShape()]
keep = [e.getID() for e in net.getEdges() if any(any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < 250 ** 2 for q in shape[::3]) for p in e.getShape())]
open(P("keep.txt"), "w").write("\n".join(keep))
run(["netconvert", "-s", P("full_bus.net.xml"), "--keep-edges.input-file", P("keep.txt"), "--keep-edges.components", "1",
     "--no-warnings", "-o", P("corridor.net.xml")])
net = sumolib.net.readNet(P("corridor.net.xml"), withPrograms=True)

# 4b. lane continuity along the corridor: every lane continues straight to the matching lane,
#     bus lane to bus lane (map-guessed junctions sometimes connect only one lane onward)
cons = []
for d in cor:
    E = cor[d]["edges"]
    for a, b in zip(E, E[1:]):
        ea, eb = net.getEdge(a), net.getEdge(b)
        va = [l for l in ea.getLanes() if l.allows("passenger") or l.allows("bus")]
        vb = [l for l in eb.getLanes() if l.allows("passenger") or l.allows("bus")]
        have = {(c.getFromLane().getIndex(), c.getToLane().getIndex()) for c in ea.getOutgoing().get(eb, [])}
        bus_b = [l for l in vb if not l.allows("passenger")]
        gen_b = [l for l in vb if l.allows("passenger")]
        gen_a = [l for l in va if l.allows("passenger")]
        for la in va:
            if not la.allows("passenger"):
                target = bus_b[0] if bus_b else vb[-1]
            else:
                k = gen_a.index(la); target = gen_b[min(k + max(0, len(gen_b) - len(gen_a)), len(gen_b) - 1)] if gen_b else vb[-1]
            if (la.getIndex(), target.getIndex()) not in have and not any(c.getFromLane() == la for c in ea.getOutgoing().get(eb, [])):
                cons.append(f'  <connection from="{a}" to="{b}" fromLane="{la.getIndex()}" toLane="{target.getIndex()}"/>')
open(P("continuity.con.xml"), "w").write("<connections>\n" + "\n".join(cons) + "\n</connections>\n")
print("added lane connections:", len(cons))
if cons:
    run(["netconvert", "-s", P("corridor.net.xml"), "-x", P("continuity.con.xml"), "--tls.rebuild", "--tls.layout", "opposites", "--no-warnings", "-o", P("corridor_fixed.net.xml")])
    os.replace(P("corridor_fixed.net.xml"), P("corridor.net.xml"))
net = sumolib.net.readNet(P("corridor.net.xml"), withPrograms=True)

# 5. bus stops on the bus lane, corridor signals
stops, by_dir, tls = [], {}, []
for d in cor:
    E = cor[d]["edges"]; by_dir[d] = []
    for bs in ET.parse(P("stops_osm.add.xml")).getroot().iter("busStop"):
        lane = bs.get("lane"); eid = lane.rsplit("_", 1)[0]
        if eid not in E or not net.hasEdge(eid): continue
        e = net.getEdge(eid); bl = [l for l in e.getLanes() if l.allows("bus") and not l.allows("passenger")]
        L = bl[0] if bl else e.getLanes()[-1]
        mid = min(max((float(bs.get("startPos", 0)) + float(bs.get("endPos", L.getLength()))) / 2, 20), L.getLength() - 5)
        sid = f"bs{d}_{len(stops)}"
        stops.append((E.index(eid), f'  <busStop id="{sid}" lane="{L.getID()}" startPos="{max(0, mid - 20):.1f}" endPos="{min(L.getLength(), mid + 20):.1f}" friendlyPos="true"/>', d, sid))
    for a, b in zip(E, E[1:]):
        for c in net.getEdge(a).getOutgoing().get(net.getEdge(b), []):
            if c.getTLSID() and c.getTLSID() not in tls: tls.append(c.getTLSID())
stops.sort()
for _, _, d, sid in stops: by_dir[d].append(sid)
open(P("corridor_stops.add.xml"), "w").write("<additional>\n" + "\n".join(s[1] for s in stops) + "\n</additional>\n")
json.dump(by_dir, open(P("stops_by_dir.json"), "w")); json.dump(cor, open(P("corridor.json"), "w")); json.dump(tls, open(P("corridor_tls.json"), "w"))
for d in cor:
    E = cor[d]["edges"]
    print(f"direction {d}: {sum(net.getEdge(e).getLength() for e in E):.0f} m, {len(by_dir[d])} stops, "
          f"{sum(net.getEdge(e).getLength() for e in E if any(l.allows('bus') and not l.allows('passenger') for l in net.getEdge(e).getLanes())):.0f} m bus lane")
print("corridor signals:", len(tls), "| network edges:", len(net.getEdges()))
