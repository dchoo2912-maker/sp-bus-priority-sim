# Real Av. Rebouças corridor (not calibrated)

This folder holds the attempt to rebuild the experiment on 2.6 km of Av. Rebouças, São Paulo,
imported from OpenStreetMap. The paper does not report controller results from it, because the
model could not reproduce the traffic CET counted (MSVP 2015): in every calibration setting it
carried only 55-65% of the measured flow and about 2,000 trips were still unfinished.

## Pipeline
    scripts/rebuild_real.sh      OSM -> SUMO network, corridor trace and trim (calls prepare_real.py, fix_lanes.py)
    scripts/median_rules.py      removes turns blocked by the median busway at unsignalled junctions
    scripts/webster.py   Webster retiming of signal plans from route flows
    scripts/two_phase.py simple two-phase plans for corridor signals
    scripts/build_real.py        demand from CET 2015 counts (cars, buses, motorcycles)
    scripts/run_real.py  one simulation with a given controller
    scripts/controllers_real.py  max-pressure and bus-priority controllers for real signal programs
    scripts/calibrate.py compares simulated counts and speeds with CET
    scripts/calib_grid.py        grid search over side-street traffic and through share -> calib_grid.jsonl
    scripts/compare_real.py      controller comparison -> results_real.csv (preliminary, not reported)

The OpenStreetMap extract is not included (38 MB); download the Av. Rebouças area with SUMO's
osmGet.py before running rebuild_real.sh.
