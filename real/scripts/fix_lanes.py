"""Rewire lane connections along the corridor: every car lane continues straight to the matching car lane
on the next stretch (merging or splitting at the outer side when the lane count changes), and the bus lane
continues to the bus lane. Wrong or missing map-guessed connections are replaced. Turns to side streets
are left as they were."""
import os, sys, json, subprocess, sumolib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
net = sumolib.net.readNet(os.path.join(ROOT, "corridor.net.xml"))
cor = json.load(open(os.path.join(ROOT, "corridor_full.json")))
dele, add = [], []
for d in cor:
    E = [e for e in cor[d]["edges"] if net.hasEdge(e)]
    for a, b in zip(E, E[1:]):
        ea, eb = net.getEdge(a), net.getEdge(b)
        veh = lambda e: [l for l in e.getLanes() if l.allows("passenger") or l.allows("bus")]
        gen = lambda e: [l for l in e.getLanes() if l.allows("passenger")]
        bus = lambda e: [l for l in e.getLanes() if l.allows("bus") and not l.allows("passenger")]
        for c in ea.getOutgoing().get(eb, []):
            if c.getFromLane() in veh(ea):
                dele.append(f'  <delete from="{a}" to="{b}" fromLane="{c.getFromLane().getIndex()}" toLane="{c.getToLane().getIndex()}"/>')
        ga, gb, ba, bb = gen(ea), gen(eb), bus(ea), bus(eb)
        pairs = set()
        if ga and gb:
            # align on the left (median) side; extra lanes on the right merge into / split from the rightmost lane
            for k in range(max(len(ga), len(gb))):
                i = len(ga) - 1 - k; j = len(gb) - 1 - k
                pairs.add((ga[max(i, 0)].getIndex(), gb[max(j, 0)].getIndex()))
        for l in ba:
            pairs.add((l.getIndex(), (bb[0] if bb else (gb[-1] if gb else veh(eb)[-1])).getIndex()))
        if not ga and gb:
            for l in ba: pairs.add((l.getIndex(), gb[-1].getIndex()))
        for i, j in sorted(pairs):
            add.append(f'  <connection from="{a}" to="{b}" fromLane="{i}" toLane="{j}"/>')
open(os.path.join(ROOT, "lanes_fixed.con.xml"), "w").write("<connections>\n" + "\n".join(dele + add) + "\n</connections>\n")
subprocess.run(["netconvert", "-s", os.path.join(ROOT, "corridor.net.xml"), "-x", os.path.join(ROOT, "lanes_fixed.con.xml"),
                "--tls.rebuild", "--tls.layout", "opposites", "--no-warnings", "-o", os.path.join(ROOT, "corridor_lanes.net.xml")], check=True)
print("rewired", len(add), "lane connections at", len({l.split('"')[1] + l.split('"')[3] for l in add}), "junction crossings")
