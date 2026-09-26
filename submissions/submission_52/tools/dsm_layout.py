"""DSM's tile layout from scratch/dsm_bc/rows.jsonl (end-of-day grids): per tile, the modal use on a
given day and its share across games; plus the mean shed distance of each tile use by day.

    python submissions/submission_52/tools/dsm_layout.py [days=3,6,9,12,18,24] [--subs 56553722,...]
"""
import json, os, sys
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = os.path.join(HERE, '..', '..', '..', 'scratch', 'dsm_bc', 'rows.jsonl')
args = [a for a in sys.argv[1:] if not a.startswith('--')]
days = [int(d) for d in (args[0] if args else '3,6,9,12,18,24').split(',')]
subs = set(int(s) for s in sys.argv[sys.argv.index('--subs') + 1].split(',')) if '--subs' in sys.argv else None
SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
sd = lambda x, y: min(abs(x - a) + abs(y - b) for a, b in SHED)
AB = {'EMPTY': '.', 'LOCKED': '#', 'WHEAT': 'w', 'CARROT': 'c', 'TOMATO': 't', 'STRAWBERRY': 'S', 'MELON': 'M',
      'WEED': ',', 'COOP0': 'o', 'PASTURE0': 'p', 'GOOSE': 'G', 'COW': 'C', 'SHEEP': 'H'}
cnt = defaultdict(Counter)       # (day, x, y) -> use counts
dist = defaultdict(list)         # (day, use) -> shed distances
n = Counter()
for line in open(ROWS, encoding='utf-8'):
    g = json.loads(line)
    if not g['match'] or (subs and g['sub'] not in subs):
        continue
    for r in g['rows']:
        d = r['x']['day']
        if d not in days:
            continue
        n[d] += 1
        for y, row in enumerate(r['grid1']):
            for x, k in enumerate(row):
                cnt[(d, x, y)][k] += 1
                dist[(d, k)].append(sd(x, y))
for d in days:
    print(f'\nday {d} ({n[d]} seat-days): modal use (share %)   legend {AB}')
    for y in range(10):
        line = ''
        for x in range(10):
            k, c = cnt[(d, x, y)].most_common(1)[0]
            line += f' {AB.get(k, "?")}{int(100 * c / n[d]):3d}'
        print(line)
    print('  mean shed distance:', ', '.join(f'{k} {sum(v) / len(v):.1f} (n/game {len(v) / n[d]:.1f})'
          for (dd, k), v in sorted(dist.items()) if dd == d and k not in ('LOCKED', 'EMPTY', 'WEED') and len(v) / n[d] >= 0.5))
