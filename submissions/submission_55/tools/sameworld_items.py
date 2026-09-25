"""Per-item same-world decomposition: top team vs clone (race_top.jsonl) against sub 54 vs the same clone (race_sub54.jsonl).
    python tools/sameworld_items.py"""
import json, collections, statistics as S
meta = {m['seed']: m for m in json.load(open('runs/sameworld_meta.json'))}
top = {json.loads(l)['seed']: json.loads(l) for l in open('runs/race_top.jsonl', encoding='utf-8')}
loc = {json.loads(l)['seed']: json.loads(l) for l in open('runs/race_sub54.jsonl', encoding='utf-8')}
ITEMS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER')
def book(g, seat):
    b = collections.defaultdict(lambda: [0, 0.0])
    for step, pid, op, item, price, inv in g['units']:
        if pid != seat: continue
        k = (op, item); b[k][0] += 1; b[k][1] += price if op == 'SELL' else -price
    spent = g['money'][seat] - 3000 - sum(v[1] for v in b.values())
    b[('OTHER', 'hire+land')] = [0, spent]
    return b
rows = []
for seed, m in meta.items():
    if not m['exact'] or seed not in loc: continue
    ts = m['topseat']
    rows.append((book(top[seed], ts), book(top[seed], 1 - ts), book(loc[seed], ts), book(loc[seed], 1 - ts)))
n = len(rows)
keys = sorted({k for r in rows for b in r for k in b})
print('%d exact worlds; mean $ per game' % n)
print('%-24s %9s %9s %9s | %9s %9s %9s || %9s' % ('', 'top', 'sub54', 'diff', 'clone|top', 'clone|us', 'diff', 'margin'))
tot = [0] * 4
for k in keys:
    v = [S.mean(r[i][k][1] for r in rows) for i in range(4)]
    tot = [a + b for a, b in zip(tot, v)]
    if max(abs(x) for x in v) < 150: continue
    print('%-24s %9.0f %9.0f %+9.0f | %9.0f %9.0f %+9.0f || %+9.0f' % ('%s:%s' % k, v[0], v[2], v[0] - v[2], v[1], v[3], v[1] - v[3], (v[0] - v[2]) - (v[1] - v[3])))
print('%-24s %9.0f %9.0f %+9.0f | %9.0f %9.0f %+9.0f || %+9.0f' % ('TOTAL', tot[0], tot[2], tot[0] - tot[2], tot[1], tot[3], tot[1] - tot[3], (tot[0] - tot[2]) - (tot[1] - tot[3])))
print()
for it in ITEMS:
    u = [S.mean(r[i][('SELL', it)][0] for r in rows) for i in range(4)]
    c = [sum(r[i][('SELL', it)][1] for r in rows) / max(1, sum(r[i][('SELL', it)][0] for r in rows)) for i in range(4)]
    print('%-11s units top %5.0f sub54 %5.0f clone|top %5.0f clone|us %5.0f   price %6.1f %6.1f %6.1f %6.1f' % (it, u[0], u[2], u[1], u[3], c[0], c[2], c[1], c[3]))
