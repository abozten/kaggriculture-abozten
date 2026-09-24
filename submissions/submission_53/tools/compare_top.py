"""Top teams vs our ladder seats: hires, planting, herd, land, revenue by item (medians/means)."""
import json, sys, statistics as S, collections
CROPS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON')
def load(f, only=None):
    rows = [json.loads(l) for l in open(f, encoding='utf-8') if '"error"' not in l]
    return [r for r in rows if not only or only in r['label']]
def summ(rows, name):
    n = len(rows)
    if not n:
        return
    med = lambda xs: S.median(xs)
    hires = [sum(r['hires_by_day']) for r in rows]
    hd = [round(S.mean(r['hires_by_day'][d] for r in rows), 1) for d in range(0, 30, 3)]
    rev = collections.Counter(); units = collections.Counter()
    for r in rows:
        for k, (u, v) in r['cash'].items():
            rev[k] += sum(v); units[k] += sum(u)
    plant = {c: round(sum(sum(r['planted'].get(c, [0] * 30)) for r in rows) / n, 1) for c in CROPS}
    tom_first = med([next((d for d in range(30) if r['planted'].get('TOMATO', [0] * 30)[d]), 30) for r in rows])
    animals = {a: round(S.mean(r['animals'][a].get('max_count', 0) for r in rows), 1) for a in ('GOOSE', 'COW', 'SHEEP')}
    land = {q: sum(1 for r in rows if q in r['quad_day']) for q in ('NE', 'SW', 'SE')}
    landd = {q: med([r['quad_day'][q] for r in rows if q in r['quad_day']] or [99]) for q in ('NE', 'SW', 'SE')}
    wins = sum(r['money'] > r['opp_money'] for r in rows)
    print(f"\n=== {name}: n={n} wins {wins} final med ${med([r['money'] for r in rows]):,.0f}")
    print(f"  hires/game med {med(hires):.0f}  mean hires by day (0,3,..27): {hd}")
    print(f"  planted/game {plant}  first tomato day med {tom_first}")
    print(f"  max herd mean {animals}  land bought (n games) {land} median day {landd}")
    ks = ['SELL:' + i for i in ('TOMATO', 'STRAWBERRY', 'MILK', 'WOOL', 'MELON', 'CARROT', 'EGG', 'FERTILIZER')]
    print("  revenue/game " + " ".join(f"{k[5:]}={rev[k]/n:,.0f}({units[k]/n:.0f}u)" for k in ks))
    w = (rev['SELL:WHEAT'] + rev['BUY_PRODUCT:WHEAT']) / n
    print(f"  wheat net {w:,.0f}  wheat bought units {-units['BUY_PRODUCT:WHEAT']/n if units['BUY_PRODUCT:WHEAT']<0 else units['BUY_PRODUCT:WHEAT']/n:.0f}")
top = load(sys.argv[1]); ours = load(sys.argv[2], 'abozten')
summ(ours, 'sub 50 ladder seats')
summ(top, 'TOP 11 teams (all)')
for t in sorted({r['label'] for r in top}):
    summ([r for r in top if r['label'] == t], t)
