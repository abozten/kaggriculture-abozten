"""p2: pd_<ep> / sub 58 in DSM's seat vs cha22, pop_robust, and pd vs sub 58, recorded worlds."""
import json, sys, collections, statistics as S
pick = {x['seed']: x for x in json.load(open('submissions/submission_59/runs/px_pick.json', encoding='utf-8'))}
res = collections.defaultdict(list)
for l in open(sys.argv[1]):
    r = json.loads(l)
    if 'm' not in r: print('ERR', r.get('error', '')[-200:]); continue
    x = pick[r['seed']]; cs = x['dsm_seat']; names = [r['a'], r['b']]
    cand = names[cs]; opp = names[1 - cs]
    cand = 'pd' if cand.startswith('pd_') else cand
    res[(cand, opp)].append(r['m'][cs] - r['m'][1 - cs])
for k, v in sorted(res.items()):
    print('%-12s vs %-12s n=%3d margin %+6.1fk ± %.1fk wins %d' % (k[0], k[1], len(v), S.mean(v) / 1e3, S.stdev(v) / len(v) ** .5 / 1e3, sum(m > 0 for m in v)))
