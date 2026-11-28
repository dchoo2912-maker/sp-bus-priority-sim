"""Run the full factorial experiment in parallel and save one row per run to results/runs.csv."""
import os, sys, itertools, csv, statistics as st
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))

CONTROLLERS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["fixed", "fixed_coord", "actuated", "mp", "mp_bus", "occ_mp", "xu_tsp"]
CARS = os.environ.get("CARS", "light,medium,heavy").split(",")
BUSES = os.environ.get("BUSES", "low,high").split(",")
SEEDS = list(range(1, 11))

def job(args):
    from run_one import run
    c, car, bus, seed = args
    rows, (sw, cv) = run(c, car, bus, seed)
    out = {"controller": c, "car_level": car, "bus_level": bus, "seed": seed}
    for k in ("car", "bus", "ped"):
        tl = [r[2] for r in rows if r[0] == k]
        out[f"{k}_n"] = len(tl)
        out[f"{k}_delay_mean"] = st.mean(tl)
        out[f"{k}_delay_sum"] = sum(tl)
        out[f"{k}_unfinished"] = sum(1 for r in rows if r[0] == k and not r[4])
    out["bus_travel_time_mean"] = st.mean(r[3] for r in rows if r[0] == "bus" and r[4])
    out["stop_wait"] = sw
    out["headway_cv"] = cv
    out["car_throughput"] = sum(1 for r in rows if r[0] == "car" and r[4])
    return out

if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    jobs = list(itertools.product(CONTROLLERS, CARS, BUSES, SEEDS))
    with Pool(2) as p, open(sys.argv[2] if len(sys.argv) > 2 else "results/runs.csv", "w", newline="") as f:
        w = None
        for i, r in enumerate(p.imap_unordered(job, jobs)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(r)); w.writeheader()
            w.writerow(r); f.flush()
            if i % 20 == 0: print(i, "done", flush=True)
