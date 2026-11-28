"""Two-phase signal plans for the corridor signals, timed with Webster's method.

Phase A: everything arriving on Av. Rebouças (both directions) + pedestrians crossing the side streets.
Phase B: everything arriving from the side streets + pedestrians crossing Rebouças.
Each change: 3 s yellow + 2 s all-red. Turning movements get 'g' (they yield to conflicting traffic).
Signals off the corridor keep their Webster-retimed default plans (from webster.py).

    python scripts/two_phase.py <net> <route files, comma-separated> <webster plans> <output>
"""
import sys, os, json, xml.etree.ElementTree as ET, sumolib, collections
sys.path.insert(0, os.path.dirname(__file__))
from webster import edge_pair_flows
SAT, YEL, AR, MIN_G, CMIN, CMAX = 1800.0, 3, 2, 10, 60, 120
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main(netfile, routes, webster_file, out):
    net = sumolib.net.readNet(netfile, withPrograms=True)
    cor = json.load(open(os.path.join(ROOT, "corridor_full.json")))
    cedges = {e for d in cor for e in cor[d]["edges"]}
    tls_ids = set(json.load(open(os.path.join(ROOT, "corridor_tls.json"))))
    crosses, links = {}, collections.defaultdict(list)
    for ev, el in ET.iterparse(netfile):
        if el.tag == "edge" and el.get("function") == "crossing":
            crosses[el.get("id")] = set(el.get("crossingEdges", "").split())
        elif el.tag == "connection" and el.get("tl") in tls_ids:
            links[el.get("tl")].append((el.get("from"), el.get("to"), el.get("fromLane"), int(el.get("linkIndex"))))
    flows = edge_pair_flows(routes)
    xml = ["<additional>"]
    for t in ET.parse(webster_file).getroot().iter("tlLogic"):
        if t.get("id") not in tls_ids:
            xml.append(ET.tostring(t, encoding="unicode").strip())
    for tid in sorted(tls_ids):
        L_ = links[tid]
        n = max(x[3] for x in L_) + 1
        A, B = ["r"] * n, ["r"] * n
        lane_flow = collections.Counter(); lanes_for = collections.defaultdict(set); group = {}
        for e, to, fl, idx in L_:
            if e in crosses:                                       # pedestrian crossing
                (B if crosses[e] & cedges else A)[idx] = "G"
                continue
            if e.startswith(":"):                                  # walking area or other internal link
                continue
            on_cor = e in cedges
            straight = to in cedges if on_cor else True
            (A if on_cor else B)[idx] = "G" if straight else "g"
            lid = f"{e}_{fl}"
            group[lid] = "A" if on_cor else "B"
            lanes_for[(e, to)].add(lid)
        for (a, b), ls in lanes_for.items():
            for l in ls: lane_flow[l] += flows.get((a, b), 0) / len(ls)
        yA = max([lane_flow[l] / SAT for l, g in group.items() if g == "A"] or [0.05])
        yB = max([lane_flow[l] / SAT for l, g in group.items() if g == "B"] or [0.05])
        L = 2 * (YEL + AR) + 2 * 2
        Y = min(yA + yB, 0.85)
        C = max(CMIN, min(CMAX, (1.5 * L + 5) / (1 - Y)))
        gA = max(MIN_G, (C - 2 * (YEL + AR)) * yA / (yA + yB)); gB = max(MIN_G, (C - 2 * (YEL + AR)) * yB / (yA + yB))
        a, b = "".join(A), "".join(B)
        ya = "".join("y" if x in "Gg" and y not in "Gg" else (x if x in "Gg" else "r") for x, y in zip(a, b))
        yb = "".join("y" if x in "Gg" and y not in "Gg" else (x if x in "Gg" else "r") for x, y in zip(b, a))
        ra = "".join(x if x in "Gg" and y in "Gg" else "r" for x, y in zip(a, b))
        rb = "".join(x if x in "Gg" and y in "Gg" else "r" for x, y in zip(b, a))
        xml.append(f'  <tlLogic id="{tid}" type="static" programID="webster" offset="0">')
        for dur, st in ((gA, a), (YEL, ya), (AR, ra), (gB, b), (YEL, yb), (AR, rb)):
            xml.append(f'    <phase duration="{round(dur)}" state="{st}"/>')
        xml.append("  </tlLogic>")
    xml.append("</additional>")
    open(out, "w").write("\n".join(xml) + "\n")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(","), sys.argv[3], sys.argv[4])
