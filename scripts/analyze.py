"""Analysis: person delay, 95 % CIs, paired tests for H1-H4, occupancy sensitivity, robustness tables, figures.

    python scripts/analyze.py [results_dir]      (default results/v2)
"""
import os, sys
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

R = sys.argv[1] if len(sys.argv) > 1 else "results/v2"
CAR_OCC, BUS_OCC = 1.4, 60          # base case; see sensitivity below
CTRL = ["fixed", "fixed_coord", "actuated", "mp", "occ_mp", "xu_tsp", "mp_bus"]
LABEL = {"fixed": "Fixed", "fixed_coord": "Fixed, coordinated", "actuated": "Actuated", "mp": "Max-pressure",
         "occ_mp": "OCC-MP (Ahmed et al.)", "xu_tsp": "MP-TSP (Xu et al.)", "mp_bus": "MP + bus priority (ours)"}
CARS = ["light", "medium", "heavy"]; BUSES = ["low", "high"]
METRICS = ["car_delay_mean", "bus_delay_mean", "ped_delay_mean", "person_delay", "bus_travel_time_mean",
           "stop_wait", "headway_cv", "car_throughput"]

def person_cols(df, car_occ=CAR_OCC, bus_occ=BUS_OCC):
    tot = df.car_delay_sum * car_occ + df.bus_delay_sum * bus_occ + df.ped_delay_sum
    people = df.car_n * car_occ + df.bus_n * bus_occ + df.ped_n
    return tot / 3600, tot / people        # person-hours, s per person

def load(path):
    df = pd.read_csv(path)
    df["person_hours"], df["person_delay"] = person_cols(df)
    return df.sort_values(["car_level", "bus_level", "controller", "seed"])

def ci(x):
    m = x.mean(); h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)); return m, h

def summarize(df):
    rows = []
    for (car, bus, c), g in df.groupby(["car_level", "bus_level", "controller"]):
        r = {"car_level": car, "bus_level": bus, "controller": c, "n": len(g)}
        for col in METRICS:
            if col in g:
                m, h = ci(g[col]); r[col] = m; r[col + "_ci"] = h
        rows.append(r)
    return pd.DataFrame(rows)

def paired(a, b):
    d = a.values - b.values
    normal = stats.shapiro(d).pvalue > 0.05 if len(set(d)) > 2 else False
    p = stats.ttest_rel(a, b).pvalue if normal else stats.wilcoxon(a, b).pvalue
    return d.mean(), p, "t" if normal else "W"

def holm(ps):
    order = np.argsort(ps); adj = np.empty(len(ps)); prev = 0
    for k, i in enumerate(order):
        prev = max(prev, min(1, (len(ps) - k) * ps[i])); adj[i] = prev
    return adj

if __name__ == "__main__":
    df = load(os.path.join(R, "runs.csv"))
    summ = summarize(df); summ.to_csv(os.path.join(R, "summary.csv"), index=False)

    tests = []
    for car in CARS:
        for bus in BUSES:
            s = df[(df.car_level == car) & (df.bus_level == bus)]
            get = lambda c, col: s[s.controller == c].set_index("seed")[col]
            for other in [c for c in CTRL if c != "mp"]:                       # H1: mp lowest car delay
                d, p, t = paired(get("mp", "car_delay_mean"), get(other, "car_delay_mean"))
                tests.append(("H1", car, bus, f"mp - {other}", "car delay (s/veh)", d, p, t))
            d, p, t = paired(get("mp", "bus_delay_mean"), get("mp_bus", "bus_delay_mean"))   # H2
            tests.append(("H2", car, bus, "mp - mp_bus", "bus delay (s/bus)", d, p, t))
            for other in [c for c in CTRL if c != "mp_bus"]:                   # H3: mp_bus lowest person delay
                d, p, t = paired(get("mp_bus", "person_delay"), get(other, "person_delay"))
                tests.append(("H3", car, bus, f"mp_bus - {other}", "person delay (s/person)", d, p, t))
    for car in CARS:                                                            # H4
        adv = {}
        for bus in BUSES:
            s = df[(df.car_level == car) & (df.bus_level == bus)]
            adv[bus] = (s[s.controller == "mp"].set_index("seed").person_delay - s[s.controller == "mp_bus"].set_index("seed").person_delay)
        d, p, t = paired(adv["high"], adv["low"])
        tests.append(("H4", car, "high vs low", "advantage(high) - advantage(low)", "person delay (s/person)", d, p, t))
    T = pd.DataFrame(tests, columns=["hyp", "car_level", "bus_level", "comparison", "metric", "mean_diff", "p", "test"])
    # Holm correction within each hypothesis family (H1, H2, H3, H4)
    T["p_holm"] = 0.0
    for h, g in T.groupby("hyp"):
        T.loc[g.index, "p_holm"] = holm(g.p.values)
    T.to_csv(os.path.join(R, "tests.csv"), index=False)

    sens = []
    for co in (1.2, 1.4, 1.6):
        for bo in (30, 60, 90):
            _, pdel = person_cols(df, co, bo)
            tmp = df.assign(pd_=pdel).groupby(["car_level", "bus_level", "controller"]).pd_.mean().unstack()
            for (car, bus), r in tmp.iterrows():
                sens.append({"car_occ": co, "bus_occ": bo, "car_level": car, "bus_level": bus,
                             "best": r.idxmin(), **{c: round(r[c], 1) for c in CTRL}})
    pd.DataFrame(sens).to_csv(os.path.join(R, "sensitivity.csv"), index=False)

    # robustness files, if present
    for name in ("noise", "realistic", "realistic_low", "detect60", "detect200", "mingreen20"):
        p = os.path.join(R, name + ".csv")
        if os.path.exists(p):
            summarize(load(p)).to_csv(os.path.join(R, f"summary_{name}.csv"), index=False)

    # figures (PNG, for the paper file)
    colors = {"fixed": "#c8c8c8", "fixed_coord": "#a8a8a8", "actuated": "#888888", "mp": "#686868",
              "occ_mp": "#d9a441", "xu_tsp": "#b07fc2", "mp_bus": "#2b7bd6"}
    for metric, ylab, fn in [("person_delay", "Average delay per person (s)", "fig_person_delay.png"),
                             ("car_delay_mean", "Average delay per car (s)", "fig_car_delay.png"),
                             ("bus_delay_mean", "Average delay per bus (s)", "fig_bus_delay.png"),
                             ("ped_delay_mean", "Average delay per pedestrian (s)", "fig_ped_delay.png")]:
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
        for ax, bus in zip(axes, BUSES):
            x = np.arange(3); w = 0.12
            for k, c in enumerate(CTRL):
                s = summ[(summ.bus_level == bus) & (summ.controller == c)].set_index("car_level").loc[CARS]
                ax.bar(x + (k - 3) * w, s[metric], w * 0.95, yerr=s[metric + "_ci"], capsize=1.5, color=colors[c], label=LABEL[c])
            ax.set_xticks(x, ["Light", "Medium", "Heavy"]); ax.set_xlabel("Car demand")
            ax.set_title(f"{'60' if bus == 'low' else '120'} buses/h per direction"); ax.spines[["top", "right"]].set_visible(False)
        axes[0].set_ylabel(ylab); axes[0].legend(frameon=False, fontsize=7)
        fig.tight_layout(); fig.savefig(os.path.join(R, fn), dpi=200); plt.close(fig)
    pd.set_option("display.width", 250)
    print(summ.pivot_table(index=["car_level", "bus_level"], columns="controller", values="person_delay").round(1))
