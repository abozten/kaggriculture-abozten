import json, sys, collections
LINE = {'WHEAT': 'WHEAT', 'FERTILIZER': 'FERT', 'CARROT': 'CARROT', 'TOMATO': 'TOMATO', 'STRAWBERRY': 'STRAW',
        'MELON': 'MELON', 'EGG': 'EGG', 'GOOSE': 'EGG', 'MILK': 'MILK', 'COW': 'MILK', 'WOOL': 'WOOL', 'SHEEP': 'WOOL'}
def lines(cash):
    o = collections.Counter()
    for k, v in cash.items():
        op, _, it = k.partition(':')
        o[LINE.get(it, 'OTHER' if op != 'BUY_LAND' else 'LAND')] += v
    return o
WINS = len(sys.argv) > 2
R = [json.loads(l) for l in open(sys.argv[1])]
cols = ['WHEAT', 'FERT', 'CARROT', 'TOMATO', 'STRAW', 'MELON', 'EGG', 'MILK', 'WOOL', 'OTHER']
print('%-10s %-16s %8s ' % ('ep', 'opp', 'margin') + ' '.join('%7s' % c for c in cols) + '  animals us/op (G,C,S)  straw/carrot/tom planted us/op')
tot = collections.Counter(); n = 0
for r in sorted(R, key=lambda r: r['margin']):
    if (r["margin"] >= 0) != WINS: continue
    a, b = lines(r['us']['cash']), lines(r['op']['cash'])
    g = {c: a[c] - b[c] for c in cols}
    tot.update(g); n += 1
    pa, pb = r['us']['placed'], r['op']['placed']
    ua, ub = r['us']['planted'], r['op']['planted']
    print('%-10d %-16s %8.0f ' % (r['ep'], r['opp'][:16], r['margin']) + ' '.join('%7.0f' % g[c] for c in cols),
          ' %s/%s' % tuple(','.join(str(p.get(k, 0)) for k in ('GOOSE', 'COW', 'SHEEP')) for p in (pa, pb)),
          ' %s/%s' % tuple(','.join(str(p.get(k, 0)) for k in ('STRAWBERRY', 'CARROT', 'TOMATO', 'MELON')) for p in (ua, ub)))
print('%-27s %8s ' % ('SUM over %d losses' % n, '') + ' '.join('%7.0f' % tot[c] for c in cols))
