"""Grid search: side-street traffic (BACKGROUND) x share of CET's count driving the whole corridor
(THROUGH_SHARE), motorcycles filtering between lanes. Scores the fit to CET's counts and speeds."""
import os, sys, itertools, json, subprocess
from multiprocessing import Pool
GRID = list(itertools.product([300, 600, 1000], [0.6, 0.8, 1.0]))
def job(a):
    bg, th = a
    env = dict(os.environ, BACKGROUND=str(bg), THROUGH_SHARE=str(th), SUBLANE="0.8")
    code = ("import sys,json; sys.path.insert(0,'scripts'); from calibrate import evaluate; "
            "print('RESULT', json.dumps(evaluate('fixed', 1)))")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    line = [l for l in out.stdout.splitlines() if l.startswith("RESULT")]
    return bg, th, (json.loads(line[0][7:]) if line else {"error": out.stderr[-300:]})
if __name__ == "__main__":
    with Pool(2) as p:
        for bg, th, r in p.imap_unordered(job, GRID):
            print(json.dumps({"bg": bg, "through": th, **r}), flush=True)
