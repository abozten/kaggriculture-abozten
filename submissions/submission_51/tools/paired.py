"""Paired comparison of candidates vs a baseline on identical (opponent, seed, seat) games.

    python tools/paired.py BASE CAND1,CAND2 OUT1.jsonl [OUT2.jsonl ...]

Per candidate and opponent: wins, mean margin, and the paired deltas vs BASE in own money
and margin (mean +- standard error). A variant identical to BASE shows delta 0 everywhere.
"""
import json, sys, collections, statistics as S

base, cands, files = sys.argv[1], sys.argv[2].split(','), sys.argv[3:]
games = {}
for f in files:
    for line in open(f):
        r = json.loads(line)
        if 'error' in r:
            continue
        for seat, (me, opp) in enumerate(((r['a'], r['b']), (r['b'], r['a']))):
            games[(me, opp, r['seed'], seat)] = (r['m'][seat], r['m'][seat] - r['m'][1 - seat])


def se(x):
    return S.stdev(x) / len(x) ** 0.5 if len(x) > 1 else float('nan')


opps = sorted({k[1] for k in games if k[0] == base})
for c in cands:
    print(f'== {c} vs {base}')
    allm, alld, allg = [], [], []
    for o in opps:
        keys = [k for k in games if k[0] == c and k[1] == o and (base, o, k[2], k[3]) in games]
        if not keys:
            continue
        mg = [games[k][1] for k in keys]
        dm = [games[k][0] - games[(base,) + k[1:]][0] for k in keys]
        dg = [games[k][1] - games[(base,) + k[1:]][1] for k in keys]
        allm += mg; alld += dm; allg += dg
        print(f'  {o:11s} n={len(keys):3d} W={sum(x > 0 for x in mg):3d} margin={S.mean(mg):+7.0f}  '
              f'd_money={S.mean(dm):+7.0f}+-{se(dm):4.0f}  d_margin={S.mean(dg):+7.0f}+-{se(dg):4.0f}  same={sum(1 for x in dm if x == 0)}')
    if allm:
        print(f'  {"ALL":11s} n={len(allm):3d} W={sum(x > 0 for x in allm):3d} margin={S.mean(allm):+7.0f}  '
              f'd_money={S.mean(alld):+7.0f}+-{se(alld):4.0f}  d_margin={S.mean(allg):+7.0f}+-{se(allg):4.0f}  same={sum(1 for x in alld if x == 0)}')
