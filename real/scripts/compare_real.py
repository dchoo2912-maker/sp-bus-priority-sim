"""Compare controllers on the real Rebouças geometry (partially calibrated demand).
    BACKGROUND=100 python scripts/compare_real.py   -> results_real.csv"""
import os, sys, csv, subprocess, statistics as st, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__))
from build_real import demand, NET, ROOT
from run_real import run
CTRL = ["fixed", "actuated", "mp", "mp_bus"]
SEEDS = [int(s) for s in os.environ.get("SEEDS", "1,2,3,4,5").split(",")]
OCC = {"car": 1.4, "moto": 1.0, "bus": 60, "ped": 1.0}

def plans(seed):
    r = demand(seed, os.path.join(ROOT, "demand"))
    plan = os.path.join(ROOT, "webster.add.xml")
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "webster.py"), NET, r[0] + "," + r[1], plan + ".default"], check=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "two_phase.py"), NET, r[0] + "," + r[1], plan + ".default", plan], check=True)
    root = ET.parse(plan).getroot()                       # actuated version of the same plans
    for t in root.iter("tlLogic"):
        t.set("type", "actuated"); t.set("programID", "actuated")
        for p in t.iter("phase"):
            if "y" not in p.get("state") and any(c in "Gg" for c in p.get("state")) and float(p.get("duration")) >= 10:
                p.set("minDur", "10"); p.set("maxDur", "60")
    ET.ElementTree(root).write(os.path.join(ROOT, "actuated.add.xml"))

if __name__ == "__main__":
    out = open(os.path.join(ROOT, "results_real.csv"), "w", newline=""); w = None
    for seed in SEEDS:
        plans(seed)
        for c in CTRL:
            rows = run(c, seed)
            r = {"controller": c, "seed": seed}
            for k in ("car", "moto", "bus", "ped"):
                v = [x[2] for x in rows if x[0] == k]; r[f"{k}_n"] = len(v); r[f"{k}_delay"] = st.mean(v) if v else 0
            tot = sum(OCC[k] * r[f"{k}_delay"] * r[f"{k}_n"] for k in OCC); ppl = sum(OCC[k] * r[f"{k}_n"] for k in OCC)
            r["person_delay"] = tot / ppl
            if w is None: w = csv.DictWriter(out, fieldnames=list(r)); w.writeheader()
            w.writerow(r); out.flush(); print(seed, c, {k: round(v, 1) if isinstance(v, float) else v for k, v in r.items() if k not in ("controller", "seed")}, flush=True)
