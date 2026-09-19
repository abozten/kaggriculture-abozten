"""Force each route plan across the 40-cell league-tape field.

The mirror sweep (plansweep.py, against submission 18) cannot answer this. Two
near-identical agents on the same route tie at a few dollars, so *any* change of
route shows up as risk and the incumbent plan 0 looks safe by construction. The
league field has no such symmetry: each cell is a real opponent's recorded tape
on that episode's own board and seed, verified by ground_truth.py to reproduce
the real episode to the dollar.
"""
import argparse, contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")
CAND = os.path.join(SUBS, "submission_16", "main.py")


class Forced(dict):
    def __init__(self, plan): super().__init__(); self.plan = plan
    def get(self, key, default=None): return self.plan


def field():
    cells = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        meta = json.load(open(os.path.join(path, "meta.json")))
        if meta["team"] == "abozten" or not meta.get("opp_rating"):
            continue
        cells.append((os.path.basename(path), meta))
    return cells


def load_mod(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def play(job):
    plan, slug, meta = job
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        cand = load_mod(CAND, "CAND")
        if plan is not None:
            cand.core.SHOP_PLANS = Forced(plan)
        tape = load_mod(os.path.join(LOGS, slug, "main.py"), "TAPE")
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [None, None]; pair[opp_seat] = tape.agent; pair[my_seat] = cand.agent
        env.run(pair)
        farms = env.steps[-1][0].observation.farms
        ok = all(str(s.status) == "DONE" for s in env.steps[-1])
    return plan, slug, farms[my_seat]["money"] - farms[opp_seat]["money"], ok


def elo(results):
    if not results or all(s == 1 for _, s in results) or all(s == 0 for _, s in results):
        return None
    lo, hi = 0.0, 5000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        exp = sum(1.0 / (1 + 10 ** ((r - mid) / 400.0)) for r, _ in results)
        act = sum(s for _, s in results)
        lo, hi = (mid, hi) if exp < act else (lo, mid)
    return (lo + hi) / 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plans", default="native,0,3,8,9,12")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    plans = [None if p == "native" else int(p) for p in args.plans.split(",")]
    cells = field()
    jobs = [(p, slug, meta) for p in plans for slug, meta in cells]
    acc, bad = {}, 0
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as pool:
        for plan, slug, margin, ok in pool.map(play, jobs):
            acc.setdefault(plan, {})[slug] = margin
            bad += 0 if ok else 1
    ratings = {slug: meta["opp_rating"] for slug, meta in cells}
    print("forced route plan across %d league cells (rating %.0f..%.0f)\n"
          % (len(cells), min(ratings.values()), max(ratings.values())))
    print("%-8s %13s %11s %10s %12s" % ("plan", "mean margin", "median", "win rate", "implied Elo"))
    for p in plans:
        v = acc[p]; m = list(v.values())
        wins = [(ratings[s], 1.0 if x > 0 else (0.5 if x == 0 else 0.0)) for s, x in v.items()]
        est = elo(wins)
        print("%-8s %13.0f %11.0f %9.0f%% %12s"
              % ("native" if p is None else p, statistics.mean(m), statistics.median(m),
                 100.0 * sum(1 for x in m if x > 0) / len(m), "%.0f" % est if est else "n/a"))
    if bad:
        print("\nNON-DONE cells: %d" % bad)
    json.dump({("native" if k is None else str(k)): v for k, v in acc.items()},
              open("field_plans.json", "w"), indent=1)
    print("\nwritten: field_plans.json")
