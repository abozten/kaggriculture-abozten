#!/usr/bin/env python3
"""Summarize tools/labor.py output: unit-turn classes per day block, carry delays per item.

    python tools/labor_report.py runs/labor1.jsonl [agent]
"""
import json, sys
from collections import Counter, defaultdict

rows = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
want = sys.argv[2] if len(sys.argv) > 2 else None
blocks = ((0, 6), (6, 11), (11, 20), (20, 30))
for r in rows:
    if 'error' in r:
        print('ERR', r['names'], r['error'][-300:]); continue
    for s in (0, 1):
        name = r['names'][s]
        if want and name != want:
            continue
        print('\n== seed %d seat %d %s money %.0f vs %.0f' % (r['seed'], s, name, r['money'][s], r['money'][1 - s]))
        for lo, hi in blocks:
            c = Counter(); ut = 0
            for t in r['turns']:
                if t[1] == s and lo <= t[0] // 24 < hi:
                    k = t[4]
                    k = 'NOOP' if k.startswith('NOOP') else k
                    c[k] += 1; ut += 1
            days = hi - lo
            eff = ut - c['MOVE'] - c['PASS'] - c['NOOP']
            print('  days %2d-%2d unit-turns/day %5.1f  ops %.2f move %.2f pass %.2f noop %.2f | moves/op %.2f  top: %s' % (
                lo, hi - 1, ut / days, eff / ut, c['MOVE'] / ut, c['PASS'] / ut, c['NOOP'] / ut, c['MOVE'] / max(1, eff),
                ', '.join('%s %.1f' % (k, v / days) for k, v in c.most_common() if k not in ('MOVE', 'PASS', 'NOOP'))[:170]))
        nc = Counter(t[4] for t in r['turns'] if t[1] == s and t[4].startswith('NOOP'))
        print('  noops:', dict(nc.most_common(8)))
        d = defaultdict(lambda: [0, 0, Counter()])
        for item, n, h, a, how in r['carry'][s]:
            d[item][0] += n; d[item][1] += n * (a - h); d[item][2][how] += n
        print('  carry:', '; '.join('%s n=%d lag %.1f %s' % (k, v[0], v[1] / max(1, v[0]), dict(v[2])) for k, v in sorted(d.items())))
