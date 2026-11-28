"""Run one simulation and return per-group delay numbers."""
import os, sys, tempfile, xml.etree.ElementTree as ET
import libsumo as tc
sys.path.insert(0, os.path.dirname(__file__))
from build_scenario import write_routes, write_additional, SIM_END
from controllers import MaxPressure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NET = os.path.join(ROOT, "net", "corridor_left.net.xml" if os.environ.get("SCENARIO") == "realistic" else "corridor.net.xml")
WARMUP = 300
TLS = ["J0","J1","J2","J3","J4"]

def run(controller, car_level, bus_level, seed, workdir=None):
    workdir = workdir or tempfile.mkdtemp(prefix="run_")
    add = os.path.join(workdir, "add.xml"); rou = os.path.join(workdir, "rou.xml")
    trip = os.path.join(workdir, "trip.xml"); stops = os.path.join(workdir, "stops.xml")
    write_additional(add, wave=int(os.environ.get('WAVE', 22))); write_routes(rou, car_level, bus_level, seed)
    tc.start(["sumo", "-n", NET, "-a", add, "-r", rou, "--seed", str(seed), "--end", str(SIM_END),
              "--tripinfo-output", trip, "--tripinfo-output.write-unfinished", "true",
              "--no-step-log", "true", "--no-warnings", "true", "--time-to-teleport", "300",
              "--pedestrian.model", "striping", "--stop-output", stops])
    mp = None
    if controller in ("fixed", "actuated", "fixed_coord"):
        for t in TLS: tc.trafficlight.setProgram(t, controller)
    else:
        mp = MaxPressure(tc, TLS, mode=controller, seed=seed)
    while tc.simulation.getTime() < SIM_END:
        tc.simulationStep()
        if mp: mp.step(tc.simulation.getTime())
    tc.close()
    return parse(trip), stop_wait(stops)

def stop_wait(stops):
    """Expected wait of a passenger arriving at random at a stop for a given line: sum(H^2) / (2 sum(H)),
    where H are the gaps between that line's departures. Averaged over stops and lines. Also returns the coefficient of variation of H."""
    import collections, statistics
    dep = collections.defaultdict(list)          # (stop, bus line) -> departure times
    for el in ET.parse(stops).getroot().iter("stopinfo"):
        if el.get("busStop") and float(el.get("ended", -1)) >= WARMUP:
            line = el.get("id").rsplit("_", 1)[0]
            dep[(el.get("busStop"), line)].append(float(el.get("ended")))
    waits, cvs = [], []
    for s, ts in dep.items():
        ts.sort(); H = [b - a for a, b in zip(ts, ts[1:])]
        if len(H) < 3: continue
        waits.append(sum(h * h for h in H) / (2 * sum(H)))
        cvs.append(statistics.pstdev(H) / statistics.mean(H))
    return (sum(waits) / len(waits), sum(cvs) / len(cvs)) if waits else (float("nan"), float("nan"))

def parse(trip):
    rows = []
    for el in ET.parse(trip).getroot():
        if el.tag == "tripinfo":
            if float(el.get("depart")) < WARMUP: continue
            kind = "bus" if el.get("vType") == "bus" else "car"
            rows.append((kind, el.get("id"), float(el.get("timeLoss")), float(el.get("duration")), not el.get("arrival", "-1").startswith("-1")))
        elif el.tag == "personinfo":
            if float(el.get("depart")) < WARMUP: continue
            w = el.find("walk")
            if w is not None:
                rows.append(("ped", el.get("id"), float(w.get("timeLoss")), float(w.get("duration")), not w.get("arrival", "-1").startswith("-1")))
    return rows

if __name__ == "__main__":
    import time, collections
    t0 = time.time()
    rows, sw = run(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]))
    print("stop wait %.1f s, headway CV %.2f" % sw)
    d = collections.defaultdict(list)
    for k, _, tl, _, _ in rows: d[k].append(tl)
    print({k: (len(v), round(sum(v)/len(v), 1)) for k, v in d.items()}, f"{time.time()-t0:.1f}s")
