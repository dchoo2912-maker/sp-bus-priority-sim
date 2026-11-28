"""Robustness check: repeat max-pressure runs with a 20 s minimum green (medium cars, both bus levels)."""
import os, sys, csv
os.environ["MP_MIN_GREEN"] = "20"
sys.path.insert(0, os.path.dirname(__file__))
from multiprocessing import Pool
from experiment import job
if __name__ == "__main__":
    jobs = [(c, car, b, s) for c in ["mp", "mp_bus"] for car in ["medium","heavy"] for b in ["low","high"] for s in range(1, 11)]
    with Pool(2) as p: rows = p.map(job, jobs)
    with open("results/robustness_mingreen20.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
