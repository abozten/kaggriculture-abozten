#!/usr/bin/env python3
"""Win rates of our candidates against each opponent (rg.py output; both seats per seed).

    python submissions/submission_58/tools/winrates.py RUN.jsonl CAND1,CAND2
"""
import collections, json, sys

rows = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
cands = sys.argv[2].split(',')
T = collections.defaultdict(lambda: [0, 0, 0, 0.0])   # (cand, opp) -> wins, draws, games, margin sum
for r in rows:
    if 'm' not in r:
        continue
    for seat, (me, opp) in enumerate(((r['a'], r['b']), (r['b'], r['a']))):
        if me not in cands:
            continue
        mg = r['m'][seat] - r['m'][1 - seat]
        t = T[(me, opp)]
        t[0] += mg > 0; t[1] += mg == 0; t[2] += 1; t[3] += mg
opps = sorted({o for (_, o) in T}, key=lambda o: (o.startswith('sub') or o in cands, o))
print('%-15s' % 'opponent' + ''.join('%26s' % c for c in cands))
for o in opps:
    cells = []
    for c in cands:
        w, d, n, s = T.get((c, o), [0, 0, 0, 0])
        cells.append('%3d/%-3d %5.1f%%  %+7.0f' % (w, n, 100 * (w + 0.5 * d) / n, s / n) if n else '-')
    print('%-15s' % o + ''.join('%26s' % x for x in cells))
for c in cands:
    tot = [sum(T[(c, o)][i] for o in opps if (c, o) in T and o not in cands) for i in range(4)]
    print('ALL (excl. h2h) %-12s %d/%d = %.1f%%  mean margin %+.0f' % (c, tot[0], tot[2], 100 * (tot[0] + 0.5 * tot[1]) / tot[2], tot[3] / tot[2]))
