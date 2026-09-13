"""Fidelity gate: C++ sale-timing margins against Python ground truth (rl/truth.json)."""
import json, os, statistics, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = os.path.join(ROOT, "rl", "cpp", "rlsim.exe")
M = {"v37": "v37", "w8": "fixed:8:wheat", "w16": "fixed:16:wheat", "w24": "fixed:24:wheat",
     "w48": "fixed:48:wheat", "react2": "react"}
truth = json.load(open(os.path.join(ROOT, "rl", "truth.json")))
print("%-10s %9s %9s  %6s %6s  %s" % ("pair", "py mean", "cpp mean", "py W", "cpp W", "corr"))
for k, v in truth.items():
    a, b = k.split(":")
    out = subprocess.run([EXE, "pair", M[a], M[b]], capture_output=True, text=True, cwd=ROOT).stdout.splitlines()
    cpp = {l.split()[0]: float(l.split()[1]) for l in out if l[:1].isdigit()}
    seeds = [s for s in v if s in cpp]
    py = [v[s] for s in seeds]; cc = [cpp[s] for s in seeds]
    try: corr = statistics.correlation(py, cc)
    except statistics.StatisticsError: corr = float("nan")
    print("%-10s %+9.0f %+9.0f  %3d/%-2d %3d/%-2d  %.2f" % (k, statistics.mean(py), statistics.mean(cc),
          sum(x > 0 for x in py), len(py), sum(x > 0 for x in cc), len(cc), corr))
