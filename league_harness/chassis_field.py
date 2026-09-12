"""Which chassis should the overlay sit on? Re-decided on the league field.

The original answer (chassis_ab.py) came from 6 seeds against the four public
agents. Two instruments in this session have now been shown to mislead on
exactly that kind of sample -- the mirror route sweep said +$2,524 where the
league field said -$20,851 -- so the chassis decision, which is the single
biggest structural choice in the submission, is worth re-reading against 71 real
opponents whose episodes reproduce to the dollar.

Each candidate is submission 16's overlay on a different vendored chassis, built
earlier by build_cand16.py and unchanged here.
"""
import argparse, contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor
from math import comb

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")
CANDS = {
    "sub16": os.path.join(SUBS, "submission_16", "main.py"),
    "fused": os.path.join(LOGS, "_c16_fused", "main.py"),
    "twocoins": os.path.join(LOGS, "_c16_twocoins", "main.py"),
    "frontier": os.path.join(LOGS, "_c16_frontier", "main.py"),
    "econ": os.path.join(LOGS, "_c16_econ", "main.py"),
    "v31": os.path.join(LOGS, "_c16_v31", "main.py"),
}


def field():
    out = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        m = json.load(open(os.path.join(path, "meta.json")))
        if m["team"] == "abozten" or not m.get("opp_rating"):
            continue
        out.append((os.path.basename(path), m))
    return out


def load(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m.agent


def play(job):
    name, slug, meta = job
    cfg = dict(meta["configuration"] or {}); cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make
            env = make("kaggriculture", configuration=cfg, debug=False)
            pair = [None, None]
            pair[opp_seat] = load(os.path.join(LOGS, slug, "main.py"), "TAPE")
            pair[my_seat] = load(CANDS[name], "CAND")
            env.run(pair)
            f = env.steps[-1][0].observation.farms
            ok = all(str(s.status) == "DONE" for s in env.steps[-1])
        return name, slug, f[my_seat]["money"] - f[opp_seat]["money"], ok
    except Exception as exc:                                  # noqa: BLE001
        return name, slug, None, repr(exc)[:80]


def elo(pairs):
    if not pairs or all(s == 1 for _, s in pairs) or all(s == 0 for _, s in pairs):
        return None
    lo, hi = 0.0, 5000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        e = sum(1.0 / (1 + 10 ** ((r - mid) / 400.0)) for r, _ in pairs)
        lo, hi = (mid, hi) if e < sum(s for _, s in pairs) else (lo, mid)
    return (lo + hi) / 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", default=",".join(CANDS))
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    names = [n for n in args.cands.split(",") if n in CANDS]
    cells = field()
    jobs = [(n, slug, m) for n in names for slug, m in cells]
    acc, errs = {}, {}
    with ProcessPoolExecutor(args.workers, max_tasks_per_child=1) as pool:
        for name, slug, margin, ok in pool.map(play, jobs):
            if margin is None:
                errs.setdefault(name, []).append(ok); continue
            acc.setdefault(name, {})[slug] = margin
    ratings = {slug: m["opp_rating"] for slug, m in cells}
    base = acc.get("sub16", {})
    print("\nchassis under submission 16's overlay, %d league cells\n" % len(cells))
    print("%-10s %6s %7s %9s %9s | %6s %6s %9s | %8s"
          % ("chassis", "cells", "win%", "mean $", "median", "flip+", "flip-", "McNemar", "Elo"))
    for n in names:
        v = acc.get(n) or {}
        if not v:
            print("%-10s  FAILED: %s" % (n, (errs.get(n) or ["?"])[0])); continue
        m = list(v.values())
        up = sum(1 for s in v if s in base and v[s] > 0 >= base[s])
        dn = sum(1 for s in v if s in base and base[s] > 0 >= v[s])
        t = up + dn
        p = 1.0 if t == 0 else sum(comb(t, i) for i in range(up, t + 1)) / 2 ** t
        e = elo([(ratings[s], 1.0 if x > 0 else (0.5 if x == 0 else 0.0)) for s, x in v.items()])
        print("%-10s %6d %6.0f%% %9.0f %9.0f | %6d %6d %9.4f | %8s"
              % (n, len(m), 100.0 * sum(1 for x in m if x > 0) / len(m),
                 statistics.mean(m), statistics.median(m), up, dn, p,
                 "%.0f" % e if e else "n/a"))
    json.dump(acc, open("chassis_field.json", "w"), indent=1)
