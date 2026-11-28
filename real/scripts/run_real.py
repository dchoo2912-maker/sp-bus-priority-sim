"""One run on the real corridor. Controllers: fixed, fixed_coord, actuated, mp, mp_bus."""
import os, sys, tempfile, xml.etree.ElementTree as ET
import libsumo as tc
sys.path.insert(0, os.path.dirname(__file__))
from build_real import demand, NET, SIM_END, TLS, ROOT, COR
from controllers_real import MaxPressureReal
WARMUP = 300

def run(controller, seed, edgedata=None):
    wd = tempfile.mkdtemp(prefix="real_")
    routes = demand(seed, os.path.join(ROOT, "demand"))
    adds = [os.path.join(ROOT, "corridor_stops.add.xml"), os.environ.get("PLAN_FILE", os.path.join(ROOT, "webster.add.xml"))]
    if controller == "actuated": adds.append(os.environ.get("ACT_FILE", os.path.join(ROOT, "actuated.add.xml")))
    if controller == "fixed_coord": adds.append(os.path.join(ROOT, "coordinated.add.xml"))
    trip = os.path.join(wd, "trip.xml")
    if edgedata:
        ed = os.path.join(wd, "ed.add.xml")
        open(ed, "w").write(f'<additional><edgeData id="m" begin="{WARMUP}" end="{SIM_END}" file="{edgedata}" excludeEmpty="true"/></additional>')
        adds.append(ed)
    tc.start(["sumo", "-n", NET, "-a", ",".join(adds), "-r", ",".join(routes), "--seed", str(seed), "--end", str(SIM_END),
              "--tripinfo-output", trip, "--tripinfo-output.write-unfinished", "true", "--no-step-log", "true",
              "--no-warnings", "true", "--time-to-teleport", "300", "--ignore-route-errors", "true"] + (["--lateral-resolution", os.environ["SUBLANE"]] if os.environ.get("SUBLANE") else []))
    mp = MaxPressureReal(tc, TLS, bus_priority=(controller == "mp_bus")) if controller in ("mp", "mp_bus") else None
    while tc.simulation.getTime() < SIM_END:
        tc.simulationStep()
        if mp: mp.step(tc.simulation.getTime())
    tc.close()
    rows = []
    for el in ET.parse(trip).getroot():
        if float(el.get("depart")) < WARMUP: continue
        if el.tag == "tripinfo":
            kind = {"bus": "bus", "moto": "moto"}.get(el.get("vType"), "car")
            # delay = time lost while driving + time waiting to enter the network
            rows.append((kind, el.get("id"), float(el.get("timeLoss")) + float(el.get("departDelay", 0)), float(el.get("duration")), not el.get("arrival", "-1").startswith("-1")))
        elif el.tag == "personinfo":
            w = el.find("walk")
            if w is not None:
                rows.append(("ped", el.get("id"), float(w.get("timeLoss")), float(w.get("duration")), not w.get("arrival", "-1").startswith("-1")))
    return rows

if __name__ == "__main__":
    import time, collections
    t0 = time.time(); rows = run(sys.argv[1], int(sys.argv[2]))
    d = collections.defaultdict(list)
    for k, _, tl, _, _ in rows: d[k].append(tl)
    print({k: (len(v), round(sum(v) / len(v), 1)) for k, v in d.items()}, f"{time.time() - t0:.0f}s")
