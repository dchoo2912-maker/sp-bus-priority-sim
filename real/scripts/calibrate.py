"""Compare one simulated morning peak with CET's 2015 data. Usage: python scripts/calibrate.py [controller] [seed]"""
import os, sys, json, subprocess, statistics as st, xml.etree.ElementTree as ET, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from build_real import demand, NET, ROOT, COR, CET
from run_real import run

E1, E2 = COR["1"]["edges"], COR["-1"]["edges"]
def seg(E, a, b): return E[E.index(a) + 1: E.index(b) + 1]
SEGS = {"toward centre, Pedroso -> Brasil": E1[:E1.index("325319809") + 1],
        "toward centre, Brasil -> Oscar Freire": seg(E1, "325319809", "705027596#6"),
        "away from centre, Oscar Freire -> Brasil": seg(E2, "262851657#1", "231345866"),
        "away from centre, Brasil -> Pedroso": E2[E2.index("231345866") + 1:]}
CET_SPEED = {"toward centre, Pedroso -> Brasil": 12.7, "toward centre, Brasil -> Oscar Freire": 13.6,
             "away from centre, Oscar Freire -> Brasil": 11.2, "away from centre, Brasil -> Pedroso": 7.9}
import sumolib
_net = sumolib.net.readNet(NET)
CORLEN = {"ne": sum(_net.getEdge(e).getLength() for e in E1), "sw": sum(_net.getEdge(e).getLength() for e in E2)}
POINT = {"1": "426510608#1", "-1": "262851657#0"}   # CET counting point: between Al. Lorena and R. Oscar Freire

def evaluate(controller="fixed", seed=1):
    routes = demand(seed, os.path.join(ROOT, "demand"))
    plan = os.path.join(ROOT, f"plan_{os.getpid()}.add.xml"); os.environ["PLAN_FILE"] = plan
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "webster.py"), NET, routes[0] + "," + routes[1], plan + ".default"], check=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "two_phase.py"), NET, routes[0] + "," + routes[1], plan + ".default", plan], check=True)
    ed = tempfile.mktemp(suffix=".xml")
    rows = run(controller, seed, edgedata=ed)
    data = {e.get("id"): e for e in ET.parse(ed).getroot().iter("edge")}
    hours = (3900 - 300) / 3600
    out = {}
    for d in ("1", "-1"):
        e = data.get(POINT[d]); out[f"count_{d}"] = float(e.get("entered", 0)) / hours if e is not None else 0
    for name, edges in SEGS.items():
        tt = sum(float(data[x].get("traveltime")) for x in edges if x in data)
        ln = sum(float(data[x].get("speed", 0)) * float(data[x].get("traveltime", 0)) for x in edges if x in data)
        out[name] = ln / tt * 3.6 if tt else float("nan")
    bus = [r for r in rows if r[0] == "bus" and r[4]]
    L = {d: sum(float(data[x].get("speed", 0)) * float(data[x].get("traveltime", 0)) for x in COR[d]["edges"] if x in data) for d in ("1", "-1")}
    out["bus_speed"] = st.mean(CORLEN[r[1].split("_")[1]] / r[3] * 3.6 for r in bus) if bus else float("nan")
    car = [r[2] for r in rows if r[0] in ("car", "moto")]
    out["car_delay"] = st.mean(car); out["n_car"] = len(car)
    out["unfinished"] = sum(1 for r in rows if not r[4])
    return out

if __name__ == "__main__":
    import time; t0 = time.time()
    o = evaluate(sys.argv[1] if len(sys.argv) > 1 else "fixed", int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    print(f"CET counting point (veh/h, cars+motos+buses): toward centre {o['count_1']:.0f} (CET 3,502)  away {o['count_-1']:.0f} (CET 2,567)")
    for k in SEGS: print(f"  {k}: {o[k]:.1f} km/h (CET 2015 {CET_SPEED[k]})")
    print(f"  bus speed incl. stops {o['bus_speed']:.1f} km/h (SPTrans corridors 2023: 20-21)  | car+moto delay {o['car_delay']:.0f} s, n {o['n_car']}, unfinished {o['unfinished']}  [{time.time()-t0:.0f}s]")
