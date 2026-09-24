"""Aggregate tools/leaks.py output for one candidate: per-game means of every leak, plus average sale price.

    python tools/leaks_report.py RUN.jsonl CAND
"""
import collections, json, sys

rows = [json.loads(l) for l in open(sys.argv[1]) if '"error"' not in l]
cand = sys.argv[2]
seats = []
for r in rows:
    for k in (0, 1):
        if (r['a'], r['b'])[k] == cand:
            seats.append((r['rec'][k], r['term'][k], r['m'][k] - r['m'][1 - k], (r['b'], r['a'])[k]))
n = len(seats)
print(f'{cand}: {n} seats, wins {sum(m > 0 for _, _, m, _ in seats)}, mean margin {sum(m for _, _, m, _ in seats) / n:+.0f}')
for key in ('decay', 'decay_weed', 'dried', 'dried_units', 'escaped', 'cap', 'care_miss', 'care_hit', 'overflow', 'floor',
            'noop', 'turns', 'overflow_day', 'floor_day', 'idle_opp', 'idle_kind'):
    tot = collections.Counter()
    for rec, _, _, _ in seats:
        tot.update(rec.get(key, {}))
    print(f'{key:12s}', {a: round(b / n, 1) for a, b in tot.most_common()})
su = collections.Counter(); sc = collections.Counter(); bu = collections.Counter(); bc = collections.Counter()
for rec, _, _, _ in seats:
    su.update(rec['sold_u']); sc.update(rec['sold_c']); bu.update(rec['bought_u']); bc.update(rec['bought_c'])
print('sold (u/game, $/game, avg $)', {i: (round(su[i] / n), round(sc[i] / n), round(sc[i] / max(1, su[i]), 1)) for i in su})
print('bought (u/game, $/game, avg $)', {i: (round(bu[i] / n), round(bc[i] / n), round(bc[i] / max(1, bu[i]), 1)) for i in bu})
print('hire cost/game', round(sum(rec['hire_cost'] for rec, _, _, _ in seats) / n))
hv = collections.defaultdict(collections.Counter)
for rec, _, _, _ in seats:
    for c, d in rec['harvest'].items():
        hv[c].update({int(a): b for a, b in d.items()})
print('harvest yields (per game)', {c: {a: round(b / n, 1) for a, b in sorted(d.items())} for c, d in hv.items()})
left = collections.Counter(); seeds = collections.Counter()
for _, t, _, _ in seats:
    left.update(t['left']); seeds.update(t['seeds'])
print('terminal left', {a: round(b / n, 2) for a, b in left.items() if b}, 'seeds', {a: round(b / n, 2) for a, b in seeds.items()})
by = collections.defaultdict(list)
for rec, _, m, o in seats:
    by[o].append((m, rec['floor'].get('STRAWBERRY', 0), rec['sold_c'].get('STRAWBERRY', 0)))
for o, v in sorted(by.items()):
    print(f'  vs {o:12s} n{len(v)} margin {sum(x[0] for x in v)/len(v):+7.0f}  straw floor {sum(x[1] for x in v)/len(v):5.1f}u  straw $ {sum(x[2] for x in v)/len(v):7.0f}')
