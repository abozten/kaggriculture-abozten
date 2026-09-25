#!/usr/bin/env python3
"""Sub 53's lost ladder worlds replayed with sub 53 / sub 54 / sub 58 in sub 53's seat.

    python submissions/submission_58/tools/losses.py runs/loss_worlds.json runs/loss.jsonl
"""
import json, sys

W = json.load(open(sys.argv[1]))
R = {}
for l in open(sys.argv[2], encoding='utf-8'):
    r = json.loads(l)
    if 'm' in r:
        R[(r['a'], r['b'], r['seed'])] = r['m']
C = [('sub53', 'sub 53'), ('nr4', 'sub 54'), ('xtb_ridge4', 'sub 58')]
print('%-12s %-15s %-6s %9s' % ('seed', 'opponent', 'exact', 'ladder') + ''.join('%10s' % n for _, n in C))
flips = {c: 0 for c, _ in C}
for w in W:
    s, o = w['seat'], w['opp']
    cells = []
    for c, _ in C:
        m = R.get((c, o, w['seed']) if s == 0 else (o, c, w['seed']))
        mg = None if m is None else m[s] - m[1 - s]
        flips[c] += mg is not None and mg > 0
        cells.append('%+10.0f' % mg if mg is not None else '%10s' % '-')
    print('%-12d %-15s %-6s %+9.0f' % (w['seed'], o, 'yes' if w['exact'] else 'fork', w['margin']) + ''.join(cells))
print('wins out of %d ladder losses: ' % len(W) + ', '.join('%s %d' % (n, flips[c]) for c, n in C))
