"""Scan every action tape (route) in a build: land-buy steps, day 6-10 animal/seed buys, tomato plants.

    python tools/routes_scan.py [build/NAME/main.py]
"""
import collections, contextlib, io, sys
path = sys.argv[1] if len(sys.argv) > 1 else 'dist/main.py'
g = {}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), g)
R = g['_ROUTES']
use = collections.Counter()
for tab in ('_R108_SHOP_ROUTES', '_R110_OLD_SHOPS', '_V92_TABLE', '_V93_ROUTE_BY_RIVAL'):
    for k, v in (g.get(tab) or {}).items():
        use[v] += 1
print('routes', len(R), 'tables', {t: len(g.get(t) or {}) for t in ('_R108_SHOP_ROUTES', '_R110_OLD_SHOPS', '_V92_TABLE')})
rows = []
for rid, tape in R.items():
    land = [t for t, a in enumerate(tape) if isinstance(a, dict) and any(o and o[0] == 'BUY_LAND' for o in a.get('market') or [])]
    buys = collections.Counter(); tom = 0; tomday = None; hires = collections.Counter()
    for t, a in enumerate(tape):
        if not isinstance(a, dict):
            continue
        for o in a.get('market') or []:
            if o and o[0] == 'BUY_ANIMAL' and 144 <= t < 264:
                buys[o[1][:2]] += o[2]
            if o and o[0] == 'HIRE':
                hires[t // 24] += 1
        for u in [a.get('farmer')] + list(a.get('hands') or []):
            if u and u[0] == 'PLANT' and len(u) > 1 and u[1] == 'TOMATO':
                tom += 1; tomday = tomday if tomday is not None else t // 24
    rows.append((land[1] // 24 if len(land) > 1 else 99, rid, [f'd{t//24}h{t%24}' for t in land], dict(buys), tom, tomday, sum(hires.values()), use[rid]))
for r in sorted(rows):
    print(f'route {r[1]:>4}  land {r[2]}  animals d6-10 {r[3]}  tomato plants {r[4]} from d{r[5]}  hires {r[6]}  table refs {r[7]}')
