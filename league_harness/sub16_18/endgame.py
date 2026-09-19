"""Is the loss made late? Track the money gap by day across every live loss cell.

Sales are attributed by patching `_process_market`, which knows the player index;
`_commit_unit` only receives the farm dict, and the agent sees a copy of it, so
identity matching there silently folded both seats into one.
"""
import contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")


def load(p, a):
    s = importlib.util.spec_from_file_location(a, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m.agent


def play(job):
    slug, meta, cand = job
    cfg = dict(meta["configuration"] or {}); cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    curve = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [None, None]
        pair[opp_seat] = load(os.path.join(LOGS, slug, "main.py"), "TAPE")
        inner = load(os.path.join(SUBS, "submission_%s" % cand, "main.py"), "OURS")

        def spy(obs, c=None):
            if int(obs["step"]) % 24 == 0:
                curve.append((int(obs["step"]) // 24,
                              obs["farms"][my_seat]["money"] - obs["farms"][opp_seat]["money"]))
            return inner(obs, c)

        pair[my_seat] = spy
        env.run(pair)
        f = env.steps[-1][0].observation.farms
    final = f[my_seat]["money"] - f[opp_seat]["money"]
    gaps = dict(curve)
    return slug, meta, final, gaps


if __name__ == "__main__":
    cells = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        m = json.load(open(os.path.join(path, "meta.json")))
        if m.get("live"):
            cells.append((os.path.basename(path), m, "16"))
    res = []
    with ProcessPoolExecutor(max_workers=6, max_tasks_per_child=1) as pool:
        for r in pool.map(play, cells):
            res.append(r)
    print("sub16 on %d live cells: money gap at day 15, 20, 25 and the final\n" % len(res))
    print("%-11s %7s %10s %10s %10s %10s %11s" %
          ("episode", "rating", "d15", "d20", "d25", "final", "peak->final"))
    swings = []
    for slug, m, final, gaps in sorted(res, key=lambda r: r[2]):
        peak = max(gaps.values()) if gaps else 0
        swings.append((peak, final, peak - final))
        print("%-11s %7.0f %10.0f %10.0f %10.0f %10.0f %11.0f"
              % (m["episode"], m.get("opp_rating") or 0, gaps.get(15, 0), gaps.get(20, 0),
                 gaps.get(25, 0), final, peak - final))
    give = [s for _, _, s in swings]
    print("\ngap surrendered between its peak and the final whistle:")
    print("  mean %.0f  median %.0f  worst %.0f  cells where the peak was a lead we lost: %d/%d"
          % (statistics.mean(give), statistics.median(give), max(give),
             sum(1 for p, f, _ in swings if p > 0 > f), len(swings)))
