import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import run_one, libsumo as tc
from controllers import MaxPressure
orig = MaxPressure.step
for ctrl in ["fixed","actuated","mp","mp_bus"]:
    n = {"g": 0}; last = {}
    real_ss = tc.simulationStep
    def ss(*a):
        real_ss(*a)
        for t in run_one.TLS:
            p = tc.trafficlight.getPhase(t)
            if p in (0,3) and last.get(t) != p: n["g"] += 1
            last[t] = p
    tc.simulationStep = ss
    run_one.run(ctrl, "medium", "high", 1)
    tc.simulationStep = real_ss
    print(ctrl, "green phases started per intersection per hour:", round(n["g"]/5/3900*3600, 1),
          "=> avg cycle", round(3900/(n["g"]/5/2), 1), "s")
