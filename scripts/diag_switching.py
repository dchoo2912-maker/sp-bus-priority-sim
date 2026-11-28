"""Diagnostic: average green duration and number of phase switches per intersection-hour."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(__file__))
import libsumo as tc, tempfile
from build_scenario import write_routes, write_additional, SIM_END
from controllers import MaxPressure
from run_one import NET, TLS
for ctrl in ["fixed", "fixed_coord", "actuated", "mp", "occ_mp", "xu_tsp", "mp_bus"]:
    w = tempfile.mkdtemp(); write_additional(w+"/a.xml", wave=16); write_routes(w+"/r.xml", "medium", "high", 1)
    tc.start(["sumo","-n",NET,"-a",w+"/a.xml","-r",w+"/r.xml","--seed","1","--end",str(SIM_END),"--no-step-log","true","--no-warnings","true"])
    mp = None
    if ctrl in ("fixed","actuated","fixed_coord"):
        for t in TLS: tc.trafficlight.setProgram(t, ctrl)
    else: mp = MaxPressure(tc, TLS, mode=ctrl, seed=1)
    green = collections.Counter(); switches = 0; last = {t: tc.trafficlight.getPhase(t) for t in TLS}
    while tc.simulation.getTime() < SIM_END:
        tc.simulationStep(); now = tc.simulation.getTime()
        if mp: mp.step(now)
        if now < 300: continue
        for t in TLS:
            p = tc.trafficlight.getPhase(t)
            if p in (0, 3): green[p] += 1
            if p != last[t] and p in (0, 3): switches += 1
            last[t] = p
    tc.close()
    tot = 5*3600
    print(f"{ctrl:9s} arterial green {green[0]/tot:.0%}  side green {green[3]/tot:.0%}  lost {1-(green[0]+green[3])/tot:.0%}  greens/int-hour {switches/5:.0f}  mean green {(green[0]+green[3])/max(switches,1):.0f}s")
