# Bus priority vs. car delay — São Paulo corridor simulation

Requirements: Python 3.9+, then
    pip install eclipse-sumo libsumo sumolib pandas scipy matplotlib

## Reproduce the paper (results go to results/v2)
    WAVE=16 python scripts/experiment.py fixed,fixed_coord,actuated,mp,mp_bus,occ_mp,xu_tsp results/v2/runs.csv   # 420 runs, ~25 min on 2 cores
    python scripts/analyze.py results/v2                                    # summary.csv, tests.csv, sensitivity.csv, figures
    python scripts/diag_switching.py                                        # green time / switching diagnostic

Robustness tests (medium demand), then rerun analyze.py to get summary_<name>.csv:
    CARS=medium MP_MIN_GREEN=20 WAVE=16 python scripts/experiment.py mp,mp_bus,occ_mp,xu_tsp results/v2/mingreen20.csv
    CARS=medium QUEUE_NOISE=0.2 BUS_MISS=0.2 WAVE=16 python scripts/experiment.py mp,mp_bus,occ_mp,xu_tsp results/v2/noise.csv
    CARS=medium BUS_DETECT=60  WAVE=16 python scripts/experiment.py mp_bus results/v2/detect60.csv
    CARS=medium BUS_DETECT=200 WAVE=16 python scripts/experiment.py mp_bus results/v2/detect200.csv
    SCENARIO=realistic CARS=medium BUSES=high WAVE=16 python scripts/experiment.py fixed,fixed_coord,actuated,mp,mp_bus,occ_mp,xu_tsp results/v2/realistic.csv
    SCENARIO=realistic CARS=medium BUSES=low  WAVE=16 python scripts/experiment.py fixed,fixed_coord,actuated,mp,mp_bus,occ_mp,xu_tsp results/v2/realistic_low.csv

One run by hand:  WAVE=16 python scripts/run_one.py mp_bus medium high 1

## Controllers (scripts/controllers.py)
- mp      plain max-pressure (Varaiya 2013)
- occ_mp  occupancy-weighted max-pressure (Ahmed, Liu & Gayah 2024)
- xu_tsp  rule-based max-pressure with transit priority (Xu et al. 2022)
- mp_bus  this study's look-ahead bus priority (bus within 120 m holds or calls green)
fixed, fixed_coord (16 s green wave with WAVE=16) and actuated are SUMO programs written by build_scenario.py.

## Files
- net/            stylized corridor (corridor.net.xml) and the left-turn version (corridor_left.net.xml)
- scripts/        build_scenario.py, controllers.py, run_one.py, experiment.py, analyze.py, diag_switching.py
- results/v2/     data and tables used in the paper
- figures/        Figures 1-3 of the paper (python scripts/make_figs.py)
- real/           attempt to model the real Av. Rebouças corridor; it could not be calibrated to CET counts, so no results from it are reported (see real/README_real.md)
