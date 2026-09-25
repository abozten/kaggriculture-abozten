"""Our results by opponent leaderboard band, from crawl.jsonl.  python tools/bands.py LB.csv crawl.jsonl SUB [SUB..]"""
import csv, json, collections, sys
lb = {int(r['TeamId']): float(r['Score']) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig'))}
rows = [json.loads(l) for l in open(sys.argv[2], encoding='utf-8')]
ME = 16709492
BANDS = [(3000, '3000+'), (2800, '2800-3000'), (2600, '2600-2800'), (2400, '2400-2600'), (2200, '2200-2400'), (-1e9, '<2200')]
for sub in map(int, sys.argv[3:]):
    bands = collections.defaultdict(list)
    for r in rows:
        ag = r['agents']
        if len(ag) != 2 or sum(a['sub'] == sub for a in ag) != 1 or any(a['team'] == ME for a in ag if a['sub'] != sub):
            continue
        me = next(a for a in ag if a['sub'] == sub); op = next(a for a in ag if a['sub'] != sub)
        if me['reward'] is None or op['reward'] is None:
            continue
        s = lb.get(op['team'])
        b = 'unranked' if s is None else next(n for t, n in BANDS if s >= t)
        bands[b].append((me['reward'] - op['reward'], op['name'], s))
    print('sub', sub, sum(map(len, bands.values())), 'games')
    for _, b in BANDS + [(0, 'unranked')]:
        if b in bands:
            ms = sorted(bands[b])
            w = sum(m > 0 for m, *_ in ms); l = sum(m < 0 for m, *_ in ms)
            print(f'  {b:10s} W{w:3d} L{l:3d}  median {ms[len(ms)//2][0]:+7.0f}  losses:', ', '.join(f'{m:+.0f} {n[:14]}({s:.0f})' for m, n, s in ms if m < 0)[:600])
