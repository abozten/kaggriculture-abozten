"""Are top teams tape agents? Per team, group its archive games by the first two shops and measure unit-command
agreement between games of the same group, per day.
    python tools/selfconsist.py ARCHIVE_DIR DATE[,DATE] TEAM[,TEAM...]"""
import json, sys, collections, itertools
import pyarrow.parquet as pq
arch, dates, teams = sys.argv[1], sys.argv[2].split(','), sys.argv[3].split(',')
games = collections.defaultdict(list)   # team -> [(shops2, unit cmds per step, money, quads by day)]
for d in dates:
    f = pq.ParquetFile('%s/replays_%s.parquet' % (arch, d))
    for rg in range(f.num_row_groups):
        for row in f.read_row_group(rg).to_pylist():
            r = json.loads(row['replay_json'])
            names = r['info'].get('TeamNames') or []
            for s, n in enumerate(names):
                if n in teams:
                    st = r['steps']
                    sh = st[-1][0]['observation']['town']['unlocked_shops']
                    cmds = []
                    for t in range(1, len(st)):
                        a = st[t][s].get('action') or {}
                        cmds.append(json.dumps([a.get('farmer')] + (a.get('hands') or [])))
                    games[n].append((tuple(sh[:2]), cmds, st[-1][0]['observation']['farms'][s]['money'], r['info']['EpisodeId']))
for n, gs in games.items():
    by = collections.defaultdict(list)
    for g in gs: by[g[0]].append(g)
    agree = [[0, 0] for _ in range(30)]
    npairs = 0
    for k, v in by.items():
        for a, b in itertools.combinations(v, 2):
            npairs += 1
            for t in range(min(len(a[1]), len(b[1]))):
                agree[t // 24][0] += a[1][t] == b[1][t]; agree[t // 24][1] += 1
    cross = [[0, 0] for _ in range(30)]
    keys = list(by)
    for k1, k2 in itertools.combinations(keys, 2):
        a, b = by[k1][0], by[k2][0]
        for t in range(min(len(a[1]), len(b[1]))):
            cross[t // 24][0] += a[1][t] == b[1][t]; cross[t // 24][1] += 1
    print('%s: %d games, %d shop pairs, %d same-pair game pairs' % (n, len(gs), len(by), npairs))
    print('  same-pair agreement by day: ' + ' '.join('%d' % (100 * x[0] / x[1]) if x[1] else '-' for x in agree))
    print('  cross-pair agreement by day: ' + ' '.join('%d' % (100 * x[0] / x[1]) if x[1] else '-' for x in cross))
