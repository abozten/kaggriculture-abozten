"""Aggregate proxy-world runs: candidate (in DSM's seat) vs px_<ep>; compares with the recorded game.
    python pxagg.py RUN.jsonl [PICK.json]"""
import json, sys, collections, statistics as S
pick = {x['ep']: x for x in json.load(open(sys.argv[2] if len(sys.argv) > 2 else 'submissions/submission_59/runs/px_pick.json', encoding='utf-8'))}
by = collections.defaultdict(dict)
for l in open(sys.argv[1], encoding='utf-8'):
    r = json.loads(l)
    if 'm' not in r:
        print('ERR', r.get('a'), r.get('b'), r.get('error', '')[-300:]); continue
    px = r['a'] if r['a'].startswith('px_') else r['b']
    ep = int(px[3:]); x = pick[ep]; cs = x['dsm_seat']
    cand = r['a'] if cs == 0 else r['b']
    cand = 'pd' if cand.startswith('pd_') else cand
    by[cand][ep] = (r['m'][cs], r['m'][1 - cs])
rec = {ep: (x['money'][x['dsm_seat']], x['money'][x['opp_seat']]) for ep, x in pick.items()}
by['recorded'] = rec
common = set.intersection(*(set(v) for v in by.values()))
print('worlds', len(common))
for c, v in sorted(by.items()):
    mg = [v[e][0] - v[e][1] for e in common]
    print('%-12s own %6.1fk opp %6.1fk margin %+6.1fk ± %.1fk wins %d/%d' % (c, S.mean(v[e][0] for e in common) / 1e3, S.mean(v[e][1] for e in common) / 1e3, S.mean(mg) / 1e3, S.stdev(mg) / len(mg) ** .5 / 1e3, sum(m > 0 for m in mg), len(mg)))
if 'xtb_ridge4' in by and 'lib3' in by:
    d = [(by['lib3'][e][0] - by['lib3'][e][1]) - (by['xtb_ridge4'][e][0] - by['xtb_ridge4'][e][1]) for e in common]
    print('lib3 - sub58 margin %+.1fk ± %.1fk' % (S.mean(d) / 1e3, S.stdev(d) / len(d) ** .5 / 1e3))
    team = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for e in common:
        t = team[pick[e]['team']]; t[0] += 1
        t[1] += by['xtb_ridge4'][e][0] > by['xtb_ridge4'][e][1]; t[2] += by['lib3'][e][0] > by['lib3'][e][1]
        t[3] += by['pd'][e][0] > by['pd'][e][1] if 'pd' in by else 0; t[4] += rec[e][0] > rec[e][1]
    print('team: n, sub58 wins, lib3 wins, pd wins, recorded DSM wins')
    for k, v in sorted(team.items(), key=lambda kv: -kv[1][0]): print('  %-28s %s' % (k.encode('ascii', 'replace').decode(), v))
