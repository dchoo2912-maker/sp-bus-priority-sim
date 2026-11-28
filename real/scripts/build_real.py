"""Demand for the real Av. Rebouças corridor, calibrated to CET's 2015 morning peak-hour counts.

CET (Mobilidade no Sistema Viário Principal 2015), Av. Rebouças between Al. Lorena and R. Oscar Freire,
morning peak hour 07:45-08:45:
  toward the centre (direction "1"): 1,977 cars, 115 city buses, 1,410 motorcycles
  away from the centre (direction "-1"): 1,908 cars, 113 city buses, 546 motorcycles
Corridor flows below are the end-to-end part of that traffic; the rest comes from background trips
that join or leave Rebouças along the way (calibrated so the simulated count matches CET's).
"""
import os, json, subprocess, sys, random
import sumo
TOOLS = os.path.join(sumo.SUMO_HOME, "tools")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NET = os.path.join(ROOT, os.environ.get("NETNAME", "corridor.net.xml"))
COR = json.load(open(os.path.join(ROOT, "corridor.json")))
STOPS = json.load(open(os.path.join(ROOT, "stops_by_dir.json")))
TLS = json.load(open(os.path.join(ROOT, "corridor_tls.json")))
SIM_END = 3900
SCALE = float(os.environ.get("DEMAND_SCALE", 1.0))          # scales all car + motorcycle demand
CET = {"1": {"car": 1977, "moto": 1410, "bus": 115}, "-1": {"car": 1908, "moto": 546, "bus": 113}}
THROUGH_SHARE = float(os.environ.get("THROUGH_SHARE", 0.6))  # part of CET's count that drives the whole corridor
BACKGROUND = float(os.environ.get("BACKGROUND", 1800))       # other car trips per hour in the area
PEDS = 3000                                                  # pedestrian trips per hour in the area
LINE_HEADWAY = 600                                           # s: each bus line every 10 min

def demand(seed, out):
    out = os.path.join(out, f"s{SCALE}_t{THROUGH_SHARE}_b{BACKGROUND:.0f}_m{os.environ.get('MOTO_FACTOR','1')}")
    os.makedirs(out, exist_ok=True)
    bg = os.path.join(out, f"bg_{seed}.rou.xml")
    if not os.path.exists(bg):
        subprocess.run([sys.executable, os.path.join(TOOLS, "randomTrips.py"), "-n", NET, "-o", bg + ".trips", "-r", bg,
                        "--seed", str(seed), "-b", "0", "-e", str(SIM_END), "-p", f"{3600 / (BACKGROUND * SCALE):.4f}",
                        "--fringe-factor", "10", "--min-distance", "300", "--vehicle-class", "passenger",
                        "--prefix", "bg", "--validate", "--remove-loops"], check=True, capture_output=True)
    ped = os.path.join(out, f"ped_{seed}.rou.xml")
    if not os.path.exists(ped):
        subprocess.run([sys.executable, os.path.join(TOOLS, "randomTrips.py"), "-n", NET, "-o", ped,
                        "--seed", str(seed + 1000), "-b", "0", "-e", str(SIM_END), "-p", f"{3600 / PEDS:.4f}",
                        "--pedestrians", "--min-distance", "150", "--max-distance", "700", "--prefix", "ped"],
                       check=True, capture_output=True)
    cor = os.path.join(out, f"cor_{seed}.rou.xml")
    rng = random.Random(seed)
    head = ['<routes>', '  <vType id="car" vClass="passenger" length="4.5"/>',
            '  <vType id="moto" vClass="motorcycle" length="2.2" width="0.8" maxSpeed="16.7" minGap="1.0" latAlignment="arbitrary" lcPushy="0.8" minGapLat="0.3"/>',
            '  <vType id="bus" vClass="bus" length="15" maxSpeed="13.89" guiShape="bus"/>']
    body = []
    for d, name in (("1", "ne"), ("-1", "sw")):
        edges = COR[d]["edges"]
        head.append(f'  <route id="r_{name}" edges="{" ".join(edges)}"/>')
        for t in ("car", "moto"):
            rate = CET[d][t] * THROUGH_SHARE * SCALE * (float(os.environ.get("MOTO_FACTOR", 1)) if t == "moto" else 1)
            body.append((0, f'  <flow id="{t}_{name}" type="{t}" route="r_{name}" begin="0" end="{SIM_END}" '
                            f'period="exp({rate / 3600:.5f})" departLane="best" departSpeed="max"/>'))
        stops = "".join(f'<stop busStop="{s}" duration="20"/>' for s in STOPS[d])
        n_lines = round(CET[d]["bus"] * LINE_HEADWAY / 3600)
        for line in range(n_lines):
            off = rng.uniform(0, LINE_HEADWAY); k = 0
            while off + k * LINE_HEADWAY < SIM_END:
                t = max(0.0, off + k * LINE_HEADWAY + rng.uniform(-30, 30))
                body.append((t, f'  <vehicle id="bus_{name}_L{line}_{k}" type="bus" route="r_{name}" depart="{t:.1f}" departLane="best">{stops}</vehicle>'))
                k += 1
    body.sort(key=lambda x: x[0])
    open(cor, "w").write("\n".join(head + [b for _, b in body] + ['</routes>']) + "\n")
    return [cor, bg, ped]
