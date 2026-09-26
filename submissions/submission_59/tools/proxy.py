#!/usr/bin/env python3
"""Top-team proxies: repaired replays of DSM's non-clone opponents in their recorded worlds.

    python submissions/submission_59/tools/proxy.py pick OUT.json [min_score=2780] [per_team=6]
    python submissions/submission_59/tools/proxy.py build PICK.json      -> build/px_<ep>, build/pd_<ep>

pick: DSM games from DSM subs NOT in lib3's library (no router leakage), opponent rated >= min_score
on the leaderboard, excluding DECEM (plays our tape) and DSM mirrors. px_<ep> replays the opponent
seat, pd_<ep> replays DSM's seat (fidelity check: px vs pd should reproduce the recorded game).
"""
import csv, glob, gzip, json, os, sys, collections
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa
ROOT = build.ROOT
LIB_SUBS = {56541087, 56527482, 56518845}


def pick(out, min_score=2780, per_team=6):
    lb = {}
    for r in csv.DictReader(open(glob.glob(os.path.join(ROOT, 'scratch', 'lb', '*.csv'))[0], encoding='utf-8-sig')):
        lb[r['TeamName']] = float(r['Score'])
    by = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(build.TAPES, '*.json.gz'))):
        t = json.load(gzip.open(f, 'rt', encoding='utf-8'))
        ds = t['dsm_seat']
        if isinstance(ds, list) or t['sub'] in LIB_SUBS:
            continue
        o = 1 - ds
        n = t['names'][o]
        if n == 'DECEM' or lb.get(n, 0) < min_score:
            continue
        by[n].append(dict(ep=t['ep'], seed=t['seed'], dsm_seat=ds, opp_seat=o, team=n,
                          money=t['money'], margin=t['money'][ds] - t['money'][o]))
    sel = []
    for n, v in by.items():
        sel += v[:per_team]
    json.dump(sel, open(out, 'w', encoding='utf-8'), indent=0, ensure_ascii=False)
    print(len(sel), 'worlds', collections.Counter(x['team'] for x in sel).most_common())


def job(x):
    import contextlib, io
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            build.build_rte('px_%d' % x['ep'], [x['ep']], seat=x['opp_seat'])
            build.build_rte('pd_%d' % x['ep'], [x['ep']], seat=x['dsm_seat'])
        return x['ep'], 'ok'
    except Exception as e:
        return x['ep'], repr(e)[:200]


if __name__ == '__main__':
    if sys.argv[1] == 'pick':
        pick(sys.argv[2], *(float(a) for a in sys.argv[3:4]), *(int(a) for a in sys.argv[4:5]))
    else:
        sel = json.load(open(sys.argv[2], encoding='utf-8'))
        with Pool(10) as p:
            for ep, st in p.imap_unordered(job, sel):
                print(ep, st, flush=True)
