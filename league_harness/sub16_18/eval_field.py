"""Score candidates against the league-tape field and read off an Elo estimate.

Each cell is a real league episode: the opponent's exact recorded action tape, on
that episode's own seed, in the seat it played, with the candidate in the seat our
agent held. `tape_fidelity.py` verifies that replaying both tapes reproduces the
recorded episode to the dollar, so the board, the town and the opponent's route
are precisely what the league ran.

Because every opponent carries its league rating, win/loss against the field
solves for the candidate's rating directly, rather than only ordering candidates.

Two limits are inherent and neither is hidden:
  * A tape cannot react. Anything a candidate does that would have provoked a
    different response from the real agent is credited too generously. Measured
    drift is small -- opponents end within ~0.5% of their recorded score -- but it
    is not zero.
  * The episodes are ones our own submissions played, so the sample is whatever
    the league paired us with, not a uniform draw.
"""
import argparse
import contextlib
import glob
import importlib.util
import io
import json
import math
import os
import statistics
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")

CANDIDATES = {
    "sub10": (os.path.join(SUBS, "submission_10", "main.py"), 2777.6),
    "sub13": (os.path.join(SUBS, "submission_13", "main.py"), 2707.0),
    "sub14": (os.path.join(SUBS, "submission_14", "main.py"), 2614.2),
    "sub16": (os.path.join(SUBS, "submission_16", "main.py"), None),
    "sub18": (os.path.join(SUBS, "submission_18", "main.py"), None),
    "sub19": (os.path.join(SUBS, "submission_19", "main.py"), None),
}

# Restrict the board to a subset of candidates without editing the table.
_ONLY = os.environ.get("KG_ONLY")
if _ONLY:
    CANDIDATES = {k: v for k, v in CANDIDATES.items() if k in _ONLY.split(",")}


def field(min_rating=0.0):
    cells = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        meta = json.load(open(os.path.join(path, "meta.json")))
        if meta["team"] == "abozten" or not meta.get("opp_rating"):
            continue
        if meta["opp_rating"] < min_rating:
            continue
        cells.append((os.path.basename(path), meta))
    return cells


def load(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.agent


def play(job):
    name, slug, meta = job
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]
    cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [None, None]
        pair[opp_seat] = load(os.path.join(LOGS, slug, "main.py"), "TAPE")
        pair[my_seat] = load(CANDIDATES[name][0], "CAND")
        env.run(pair)
        farms = env.steps[-1][0].observation.farms
        statuses = [str(s.status) for s in env.steps[-1]]
    mine, theirs = farms[my_seat]["money"], farms[opp_seat]["money"]
    return name, slug, mine - theirs, theirs - meta["reward"], statuses


def elo(results):
    """Maximum-likelihood rating from (opponent_rating, score) pairs."""
    if not results or all(s == 1 for _, s in results) or all(s == 0 for _, s in results):
        return None
    lo, hi = 0.0, 5000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        expected = sum(1.0 / (1 + 10 ** ((r - mid) / 400.0)) for r, _ in results)
        actual = sum(s for _, s in results)
        if expected < actual:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-rating", type=float, default=0.0)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()

    cells = field(args.min_rating)
    jobs = [(n, slug, meta) for n in CANDIDATES for slug, meta in cells]
    acc, drift, bad = {}, [], []
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as pool:
        for name, slug, margin, dr, statuses in pool.map(play, jobs):
            acc.setdefault(name, {})[slug] = margin
            drift.append(dr)
            if any(s != "DONE" for s in statuses):
                bad.append((name, slug, statuses))

    ratings = {slug: meta["opp_rating"] for slug, meta in cells}
    print("league-tape field: %d real opponents, rating %.0f..%.0f (mean %.0f)\n"
          % (len(cells), min(ratings.values()), max(ratings.values()),
             statistics.mean(ratings.values())))
    print("%-8s %13s %11s %10s %12s %10s" %
          ("cand", "mean margin", "median", "win rate", "implied Elo", "actual"))
    for name, (_, actual) in CANDIDATES.items():
        vals = acc[name]
        m = list(vals.values())
        wins = [(ratings[s], 1.0 if v > 0 else (0.5 if v == 0 else 0.0)) for s, v in vals.items()]
        est = elo(wins)
        print("%-8s %13.0f %11.0f %9.0f%% %12s %10s"
              % (name, statistics.mean(m), statistics.median(m),
                 100.0 * sum(1 for v in m if v > 0) / len(m),
                 "%.0f" % est if est else "n/a",
                 "%.1f" % actual if actual else "pending"))

    print("\ntape drift: opponents end %.0f from their recorded score on average "
          "(max |%.0f|)" % (statistics.mean(drift), max(abs(d) for d in drift)))
    if bad:
        print("NON-DONE (%d): %s" % (len(bad), bad[:5]))
    json.dump({n: acc[n] for n in acc}, open(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "field_results.json"), "w"), indent=1)
