#!/usr/bin/env python3
"""Walking slack in executed unit-days: actual moves vs a re-ordered visit of the same op stops.

    python tools/tspbound.py runs/labor1.jsonl [agent]

Per (seat, day, unit): the stops are the tiles where the unit did state-changing ops, in order.
Bound = open path from the unit's first position through all stops (2-opt + or-opt, stops that
are shed ops keep their relative order with everything? no: pure bound, no precedence).
"""
import json, sys, random
from collections import defaultdict

def L(p, path):
    d = 0; cur = p
    for q in path:
        d += abs(q[0] - cur[0]) + abs(q[1] - cur[1]); cur = q
    return d

def improve(start, stops):
    best = list(stops); bl = L(start, best)
    changed = True
    while changed:
        changed = False
        n = len(best)
        for i in range(n):
            for j in range(i + 1, n):
                cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                cl = L(start, cand)
                if cl < bl:
                    best, bl, changed = cand, cl, True
        for i in range(n):
            for j in range(n):
                if i == j: continue
                c = best[:i] + best[i + 1:]
                c.insert(j, best[i])
                cl = L(start, c)
                if cl < bl:
                    best, bl, changed = c, cl, True
    return bl

rows = [json.loads(l) for l in open(sys.argv[1])]
want = sys.argv[2] if len(sys.argv) > 2 else 'nr4'
for r in rows:
    s = r['names'].index(want)
    ud = defaultdict(list)
    for t in r['turns']:
        if t[1] == s:
            ud[(t[0] // 24, t[2])].append(t)
    agg = defaultdict(lambda: [0, 0, 0, 0])
    for (day, u), ts in ud.items():
        ts.sort()
        start = (ts[0][5], ts[0][6])
        moves = sum(1 for t in ts if t[4] == 'MOVE')
        stops = []
        for t in ts:
            if t[4] not in ('MOVE', 'PASS') and not t[4].startswith('NOOP'):
                p = (t[5], t[6])
                if not stops or stops[-1] != p:
                    stops.append(p)
        seq = L(start, stops)
        b = improve(start, stops) if len(stops) > 1 else seq
        blk = 0 if day < 6 else 1 if day < 11 else 2 if day < 20 else 3
        a = agg[blk]; a[0] += moves; a[1] += seq; a[2] += b; a[3] += 1
    print(r['seed'], want, ' | '.join('blk%d moves %d seqlen %d bound %d (%.0f%%) /day %.1f' % (k, a[0], a[1], a[2], 100 * (a[1] - a[2]) / max(1, a[1]), (a[1] - a[2]) / {0: 6, 1: 5, 2: 9, 3: 10}[k]) for k, a in sorted(agg.items())))
