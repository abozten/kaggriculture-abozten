"""Per-item anatomy of e2e rows (E2E_ITEMS=1): mean [sold units, cash] for us and the rival, and the
paired variant-minus-base difference per item.

    python submissions/submission_52/tools/e2eitems.py OUT.jsonl VARIANT [--base sub52] [--rival cha22]
"""
import json, sys
from collections import defaultdict

args = [a for a in sys.argv[1:] if not a.startswith('--')]
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
base, rival = opt('--base', 'sub52'), opt('--rival', None)
args = [a for a in args if a not in (base, rival)]
paths, var = args[:-1], args[-1]
rows = [json.loads(l) for path in paths for l in open(path, encoding='utf-8')]
rows = [r for r in rows if 'items' in r and (rival is None or r['b'] == rival) and not r.get('errors')
        and not (r['m'] == 3000 and r.get('secs', 99) < 40) and not ('alive' in r and min(r['alive']) < 700)]
rows = list({(r['a'], r['b'], r['seed'], r['seat']): r for r in rows}.values())
idx = {(r['a'], r['b'], r['seed'], r['seat']): r for r in rows}
ITEMS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER')
acc = defaultdict(float)
n = 0
for r in rows:
    if r['a'] != var:
        continue
    b = idx.get((base, r['b'], r['seed'], r['seat']))
    if not b:
        continue
    n += 1
    for side in (0, 1):
        for it in ITEMS:
            for k, j in (('u', 1), ('c', 2)):
                acc[(side, it, k, 'v')] += r['items'][side][it][j]
                acc[(side, it, k, 'b')] += b['items'][side][it][j]
print(f'{n} paired games; per game means.  us: base -> variant (delta) | rival: base -> variant (delta)')
print(f'{"item":11s} {"us units":>16s} {"us cash":>24s} | {"rival units":>16s} {"rival cash":>24s}')
tot = [0, 0]
for it in ITEMS:
    line = f'{it:11s}'
    for side in (0, 1):
        ub, uv = acc[(side, it, 'u', 'b')] / n, acc[(side, it, 'u', 'v')] / n
        cb, cv = acc[(side, it, 'c', 'b')] / n, acc[(side, it, 'c', 'v')] / n
        tot[side] += cv - cb
        line += f' {ub:6.0f}->{uv:6.0f}  {cb:8.0f}->{cv:8.0f} ({cv - cb:+7.0f})' + (' |' if side == 0 else '')
    print(line)
print(f'total cash delta: us {tot[0]:+.0f}, rival {tot[1]:+.0f}, margin {tot[0] - tot[1]:+.0f}')
