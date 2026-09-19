"""Held-out check on the live tapes: run the submission that actually played the
episode against the opponent's tape, and compare both sides to the recorded
rewards. A tape that does not reproduce its own episode is not evidence.
"""
import contextlib, glob, importlib.util, io, json, os, statistics
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SUBS = os.path.join(ROOT, "submissions")
SUB_OF = {56141140: 9, 56151231: 10, 56151238: 11, 56162606: 12, 56166205: 13,
          56169455: 14, 56181579: 16, 56181574: 18}


def cells():
    out = []
    for path in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
        meta = json.load(open(os.path.join(path, "meta.json")))
        if meta.get("live") and meta.get("our_sub") in SUB_OF:
            out.append((os.path.basename(path), meta))
    return out


def load(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m.agent


def play(job):
    slug, meta = job
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp_seat, my_seat = meta["seat"], 1 - meta["seat"]
    label = SUB_OF[meta["our_sub"]]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [None, None]
        pair[opp_seat] = load(os.path.join(LOGS, slug, "main.py"), "TAPE")
        pair[my_seat] = load(os.path.join(SUBS, "submission_%d" % label, "main.py"), "OURS")
        env.run(pair)
        f = env.steps[-1][0].observation.farms
    return (slug, label, meta, f[my_seat]["money"], f[opp_seat]["money"])


if __name__ == "__main__":
    todo = cells()
    res = []
    with ProcessPoolExecutor(max_workers=6, max_tasks_per_child=1) as pool:
        for r in pool.map(play, todo):
            res.append(r)
    print("replaying %d live episodes with the submission that played them\n" % len(res))
    print("%-11s %-5s %9s %9s %7s | %9s %9s %7s" %
          ("episode", "sub", "ours now", "recorded", "err", "theirs now", "recorded", "err"))
    ea, eb, winner_ok = [], [], 0
    for slug, label, meta, mine, theirs in sorted(res, key=lambda r: r[2]["episode"]):
        ra, rb = meta["our_reward"], meta["reward"]
        ea.append(abs(mine - ra)); eb.append(abs(theirs - rb))
        if (mine > theirs) == (ra > rb):
            winner_ok += 1
        print("%-11s %-5d %9.0f %9.0f %7.0f | %9.0f %9.0f %7.0f"
              % (meta["episode"], label, mine, ra, mine - ra, theirs, rb, theirs - rb))
    print("\nexact: %d/%d ours, %d/%d theirs | mean abs err ours %.0f theirs %.0f | winner kept %d/%d"
          % (sum(1 for x in ea if x == 0), len(ea), sum(1 for x in eb if x == 0), len(eb),
             statistics.mean(ea), statistics.mean(eb), winner_ok, len(res)))
