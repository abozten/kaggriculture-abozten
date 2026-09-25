#!/usr/bin/env python3
"""Paired deltas vs a baseline, split by the world's shop draws.

    python tools/split.py BASE CAND1,CAND2 OUT1.jsonl [OUT2.jsonl ...]

Groups: yarn = a YARN_STORE is ever drawn; milkN = number of PIZZA/ICE_CREAM/SMOOTHIE draws.
"""
import json, sys, statistics as S
from collections import defaultdict

base, cands, files = sys.argv[1], sys.argv[2].split(','), sys.argv[3:]
games = {}
for f in files:
    for line in open(f):
        r = json.loads(line)
        if 'error' in r:
            continue
        for seat, (me, opp) in enumerate(((r['a'], r['b']), (r['b'], r['a']))):
            games[(me, opp, r['seed'], seat)] = (r['m'][seat], r['m'][seat] - r['m'][1 - seat], r.get('shops') or [])


def se(x):
    return S.stdev(x) / len(x) ** 0.5 if len(x) > 1 else float('nan')


def group(shops):
    y = 'yarn' if 'YARN_STORE' in shops else 'noyarn'
    m = sum(s in ('PIZZA_SHOP', 'ICE_CREAM_SHOP', 'SMOOTHIE_SHOP') for s in shops)
    return y, 'milk%d' % min(m, 3)


for c in cands:
    print('== %s vs %s' % (c, base))
    g = defaultdict(lambda: [[], [], []])
    for k, v in games.items():
        if k[0] != c:
            continue
        b = games.get((base,) + k[1:])
        if not b:
            continue
        for key in group(v[2]) + ('ALL',):
            g[key][0].append(v[0] - b[0]); g[key][1].append(v[1] - b[1]); g[key][2].append(v[1] > 0)
    for key in sorted(g):
        dm, dg, w = g[key]
        print('  %-7s n=%3d  d_own %+6.0f +-%4.0f  d_margin %+6.0f +-%4.0f  wins %d' % (key, len(dm), S.mean(dm), se(dm), S.mean(dg), se(dg), sum(w)))
