"""Screen several overlay settings at once on the full field, scored on outcomes.

Each arm is a `;`-separated list of VAR=VALUE, applied as environment overrides
the overlay already supports. The base arm is the shipped configuration.
"""
import argparse, contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor
from math import comb

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")
VARS = ("KG_HARVEST", "KG_HARVEST_FRAC", "KG_FRONTRUN", "KG_FRONTRUN_FRAC",
        "KG_GLUT_ONLY", "KG_AIM", "KG_AIM_FRAC", "KG_LAST", "KG_TERM",
        "KG_TERM_START", "KG_TERM_END", "KG_TERM_OPEN", "KG_TERM_CLOSE",
        "KG_RIVAL", "KG_RIVAL_SCALE", "KG_RIVAL_LEAD", "KG_RIVAL_TRAIL",
        "KG_RIVAL_START", "KG_TAPER", "KG_FERT", "KG_DEPRESSED",
        "KG_DEPRESSED_LEVEL", "KG_DEPRESSED_FRAC", "KG_IDLE", "KG_SALE_HORIZON",
        "KG_ROUTE_FALLBACK", "KG_SLOTS", "KG_RELIEF")


def field():
    out = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        m = json.load(open(os.path.join(path, "meta.json")))
        if m["team"] == "abozten" or not m.get("opp_rating"):
            continue
        out.append((os.path.basename(path), m))
    return out


def load_mod(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def play(job):
    arm, spec, slug, meta, cand = job
    for v in VARS:
        os.environ.pop(v, None)
    if spec:
        for kv in spec.split(";"):
            k, _, val = kv.partition("=")
            os.environ[k.strip()] = val.strip()
    cfg = dict(meta["configuration"] or {}); cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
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


def mcnemar(up, dn):
    n = up + dn
    return 1.0 if n == 0 else sum(comb(n, i) for i in range(up, n + 1)) / 2 ** n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", required=True,
                    help="pipe-separated; each is NAME:VAR=VAL;VAR=VAL (empty spec = base)")
    ap.add_argument("--cand", default="19")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tag", default="screen")
    args = ap.parse_args()
    arms = []
    for chunk in args.arms.split("|"):
        name, _, spec = chunk.partition(":")
        arms.append((name.strip(), spec.strip()))
    cells = field()
    jobs = [(n, s, slug, m, args.cand) for n, s in arms for slug, m in cells]
    acc, bad = {}, 0
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as pool:
        for arm, slug, margin, ok in pool.map(play, jobs):
            acc.setdefault(arm, {})[slug] = margin
            bad += 0 if ok else 1
    base = acc[arms[0][0]]
    print("\nscreen on %d cells, candidate sub%s (base = %s)\n" % (len(cells), args.cand, arms[0][0]))
    print("%-14s %6s %7s %9s | %6s %6s %9s" %
          ("arm", "wins", "win%", "mean $", "flip+", "flip-", "McNemar"))
    for n, _ in arms:
        v = acc[n]
        wins = sum(1 for s in v if v[s] > 0)
        up = sum(1 for s in v if v[s] > 0 >= base[s])
        dn = sum(1 for s in v if base[s] > 0 >= v[s])
        print("%-14s %6d %6.0f%% %9.0f | %6d %6d %9.4f"
              % (n, wins, 100.0 * wins / len(v), statistics.mean(v.values()),
                 up, dn, mcnemar(up, dn)))
    if bad:
        print("\nNON-DONE: %d" % bad)
    json.dump(acc, open("%s.json" % args.tag, "w"), indent=1)
