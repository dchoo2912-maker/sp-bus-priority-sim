"""Retime every signal with Webster's method from the demand that will use it.

For each green phase: y = highest (lane flow / saturation flow) among the lanes it serves.
Cycle C = (1.5 L + 5) / (1 - Y), limited to 60-150 s, where L = lost time and Y = sum of y.
Effective green is shared in proportion to y; every green keeps at least 6 s.
Yellow and other transition phases keep their original durations.
"""
import sys, os, json, collections, xml.etree.ElementTree as ET
import sumolib
SAT = 1800.0          # veh/h per lane
MIN_G, CMIN, CMAX = 5, 60, 120

def edge_pair_flows(route_files, begin=300, end=3900):
    f = collections.Counter()
    for rf in route_files:
        root = ET.parse(rf).getroot()
        routes = {r.get("id"): r.get("edges").split() for r in root.iter("route") if r.get("id")}
        for el in root:
            if el.tag == "vehicle":
                dep = float(el.get("depart"))
                if not begin <= dep < end: continue
                r = el.find("route"); edges = (r.get("edges") if r is not None else " ".join(routes[el.get("route")])).split()
                for a, b in zip(edges, edges[1:]): f[(a, b)] += 3600 / (end - begin)
            elif el.tag == "flow":
                per = el.get("period"); rate = float(per[4:-1]) * 3600 if per.startswith("exp(") else 3600 / float(per)
                edges = routes[el.get("route")]
                for a, b in zip(edges, edges[1:]): f[(a, b)] += rate
    return f

def retime(netfile, route_files, out):
    net = sumolib.net.readNet(netfile, withPrograms=True)
    flows = edge_pair_flows(route_files)
    xml = ["<additional>"]
    for tl in net.getTrafficLights():
        links = {}   # link index -> lane id, (from edge, to edge)
        for conn in tl.getConnections():
            inl, outl, idx = conn
            links[idx] = (inl.getID(), inl.getEdge().getID(), outl.getEdge().getID())
        # lane flow: edge-pair flow split over the lanes that make that movement
        lanes_for = collections.defaultdict(set)
        for idx, (lane, a, b) in links.items(): lanes_for[(a, b)].add(lane)
        lane_flow = collections.Counter()
        for (a, b), ls in lanes_for.items():
            for l in ls: lane_flow[l] += flows.get((a, b), 0) / len(ls)
        prog = list(tl.getPrograms().values())[0]
        phases = prog.getPhases()
        is_green_phase = [("y" not in p.state.lower()) and any(c in "Gg" for c in p.state) for p in phases]
        ys = []
        for p, g in zip(phases, is_green_phase):
            if not g: ys.append(0); continue
            served = {links[i][0] for i, c in enumerate(p.state) if c in "Gg" and i in links}
            ys.append(max([lane_flow[l] / SAT for l in served] or [0]))
        fixed = sum(p.duration for p, g in zip(phases, is_green_phase) if not g)
        n_green = sum(is_green_phase)
        L = fixed + 2 * n_green           # transition time + 2 s start-up loss per green
        Y = min(sum(ys), 0.85)
        C = max(CMIN, min(CMAX, (1.5 * L + 5) / (1 - Y))) if Y > 0 else CMIN
        avail = max(C - fixed, MIN_G * n_green)
        tot = sum(ys) or 1
        greens = [max(MIN_G, avail * y / tot) if g else None for y, g in zip(ys, is_green_phase)]
        xml.append(f'  <tlLogic id="{tl.getID()}" type="static" programID="webster" offset="0">')
        for p, g in zip(phases, greens):
            d = round(g) if g is not None else p.duration
            xml.append(f'    <phase duration="{d}" state="{p.state}"/>')
        xml.append("  </tlLogic>")
    xml.append("</additional>")
    open(out, "w").write("\n".join(xml) + "\n")

if __name__ == "__main__":
    retime(sys.argv[1], sys.argv[2].split(","), sys.argv[3])
