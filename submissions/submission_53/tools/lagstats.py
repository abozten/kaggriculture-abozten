"""Gather->sale lag and sale/gather hours per agent and cash item, from saved full replays."""
import json, gzip, glob, collections, os, sys
CASH = ("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL")
PROD = {"GOOSE": "EGG", "COW": "MILK", "SHEEP": "WOOL"}


def tiles_items(farm):
    out = {}
    for y, row in enumerate(farm['tiles']):
        for x, t in enumerate(row):
            if isinstance(t, dict):
                it = t.get('crop') if t.get('kind') == 'PLANT' else PROD.get(t.get('animal'))
                if it in CASH:
                    out[(x, y)] = (it, t.get('yield_units', 0))
    return out


lag = collections.defaultdict(list); hours = collections.defaultdict(collections.Counter); gh = collections.defaultdict(collections.Counter)
for f in glob.glob(sys.argv[1] if len(sys.argv) > 1 else 'submissions/submission_53/replays/*.json.gz'):
    d = json.load(gzip.open(f, 'rt')); st = d['steps']; names = os.path.basename(f).split('__')[:2]
    for seat in (0, 1):
        q = collections.defaultdict(collections.deque)
        for s in range(1, len(st)):
            f0 = st[s - 1][0]['observation']['farms'][seat]; f1 = st[s][0]['observation']['farms'][seat]
            t0 = tiles_items(f0); t1 = tiles_items(f1)
            for pos, (it, y) in t0.items():
                y1 = t1[pos][1] if pos in t1 and t1[pos][0] == it else 0
                if y > 0 and y1 < y and (pos in t1 or it in ('CARROT', 'MELON')):
                    q[it].append([s - 1, y - y1]); gh[(names[seat], it)][(s - 1) % 24] += y - y1
            sh0 = st[s - 1][seat]['observation']['private']['shed']; sh1 = st[s][seat]['observation']['private']['shed']
            act = st[s][seat]['action'] or {}
            for o in act.get('market') or []:
                if o and o[0] == 'SELL' and o[1] in CASH:
                    it = o[1]; n = max(0, min(int(o[2]), sh0.get(it, 0) + 30) - 0)
                    n = min(int(o[2]), max(0, sh0.get(it, 0) - sh1.get(it, 0)) + 0) if sh0.get(it, 0) >= sh1.get(it, 0) else 0
                    hours[(names[seat], it)][(s - 1) % 24] += n
                    while n > 0 and q[it]:
                        g = q[it][0]; k = min(n, g[1]); lag[(names[seat], it)] += [s - 1 - g[0]] * k; g[1] -= k; n -= k
                        if g[1] == 0: q[it].popleft()
for k in sorted(lag):
    v = sorted(lag[k])
    print(k, 'n', len(v), 'lag p10/p50/p90', v[len(v) // 10], v[len(v) // 2], v[9 * len(v) // 10])
    print('    sell-hours  ', dict(sorted(hours[k].items())))
    print('    gather-hours', dict(sorted(gh[k].items())))
