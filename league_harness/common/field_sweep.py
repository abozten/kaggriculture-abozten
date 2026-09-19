"""Sweep any overlay setting across the 40-cell league field, paired per cell.

The overlay's knobs were largely tuned in mirror A/B against our own earlier
submissions. Its own notes record a lever that a mirror liked (p=0.035) and the
field then measured at -$1,328 a game, because in a mirror both sides dump into
the same collapsing curve and the comparison is nearly symmetric. So every knob
is worth re-reading here, against opponents that are not us.

Reported paired: each arm plays the identical 40 cells as the baseline, so the
sign test is over matched pairs, not independent samples.
"""
import argparse, contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor
from math import comb

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")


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
    arm, env_kv, slug, meta, cand = job
    for k, v in env_kv.items():
        os.environ[k] = str(v)
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        c = load_mod(os.path.join(SUBS, "submission_%s" % cand, "main.py"), "CAND")
        t = load_mod(os.path.join(LOGS, slug, "main.py"), "TAPE")
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [None, None]; pair[opp_seat] = t.agent; pair[my_seat] = c.agent
        env.run(pair)
        f = env.steps[-1][0].observation.farms
        ok = all(str(s.status) == "DONE" for s in env.steps[-1])
    return arm, slug, f[my_seat]["money"] - f[opp_seat]["money"], ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--var", required=True, help="env var to sweep, e.g. KG_HARVEST_FRAC")
    ap.add_argument("--values", required=True, help="comma-separated; 'base' = leave unset")
    ap.add_argument("--cand", default="19")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tag", default="sweep")
    args = ap.parse_args()

    arms = [(v, {} if v == "base" else {args.var: v}) for v in args.values.split(",")]
    cells = field()
    jobs = [(a, kv, slug, meta, args.cand) for a, kv in arms for slug, meta in cells]
    acc, bad = {}, 0
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as pool:
        for arm, slug, margin, ok in pool.map(play, jobs):
            acc.setdefault(arm, {})[slug] = margin
            bad += 0 if ok else 1

    ratings = {slug: meta["opp_rating"] for slug, meta in cells}
    base = acc.get("base") or acc[arms[0][0]]
    print("%s on %d league cells (candidate sub%s)\n" % (args.var, len(cells), args.cand))
    print("%-10s %13s %11s %10s | %12s %8s %8s %8s"
          % ("value", "mean margin", "median", "win rate", "vs base", "better", "worse", "p"))
    for arm, _ in arms:
        v = acc[arm]; m = list(v.values())
        d = [v[s] - base[s] for s in v]
        nz = [x for x in d if x]
        w = sum(1 for x in nz if x > 0); n = len(nz)
        p = sum(comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0
        print("%-10s %13.0f %11.0f %9.0f%% | %12.0f %8d %8d %8.3f"
              % (arm, statistics.mean(m), statistics.median(m),
                 100.0 * sum(1 for x in m if x > 0) / len(m),
                 statistics.mean(d), w, n - w, p))
    if bad:
        print("\nNON-DONE cells: %d" % bad)
    json.dump(acc, open("%s.json" % args.tag, "w"), indent=1)


if __name__ == "__main__":
    main()
