"""Fidelity gate for non-V37 opponents: Python (spec at seat 0 vs opp) against C++ xpair."""
import json, os, statistics, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = os.path.join(ROOT, "rl", "cpp", "rlsim.exe")
M = {"v37": "v37", "w8": "fixed:8:wheat", "w16": "fixed:16:wheat", "react2": "react"}
truth = json.load(open(os.path.join(ROOT, "rl", "truth_x.json")))
cache = {}
out = subprocess.run([EXE, "xpair", "v37"], capture_output=True, text=True, cwd=ROOT).stdout.splitlines()
cache["v37"] = {l.split()[0]: float(l.split()[1]) for l in out if l.startswith("x_")}
print("%-22s %9s %9s %9s  %6s %6s  %s" % ("pair", "py", "cpp", "py-v37", "py W", "cpp W", "corr(delta vs v37)"))
for k, v in sorted(truth.items(), key=lambda kv: (kv[0].split(":")[1], kv[0])):
    a, opp = k.split(":")
    if a not in M: continue
    if a not in cache:
        out = subprocess.run([EXE, "xpair", M[a]], capture_output=True, text=True, cwd=ROOT).stdout.splitlines()
        cache[a] = {l.split()[0]: float(l.split()[1]) for l in out if l.startswith("x_")}
    cpp = {s: cache[a].get("x_%s_%s_0" % (opp, s)) for s in v}
    seeds = [s for s in v if cpp[s] is not None]
    py = [v[s] for s in seeds]; cc = [cpp[s] for s in seeds]
    base = truth.get("v37:" + opp, {})
    dpy = [v[s] - base[s] for s in seeds if s in base]
    dcc = [cpp[s] - cache.get("v37", {}).get("x_%s_%s_0" % (opp, s), 0) for s in seeds if s in base] if "v37" in cache else []
    try: corr = statistics.correlation(dpy, dcc) if a != "v37" else float("nan")
    except statistics.StatisticsError: corr = float("nan")
    print("%-22s %+9.0f %+9.0f %+9.0f  %3d/%-2d %3d/%-2d  %.2f   cpp-v37 %+.0f" % (k, statistics.mean(py), statistics.mean(cc),
          statistics.mean(dpy) if dpy else 0, sum(x > 0 for x in py), len(py), sum(x > 0 for x in cc), len(cc), corr,
          statistics.mean(dcc) if dcc else 0))
