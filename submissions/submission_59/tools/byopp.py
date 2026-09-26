"""Per-opponent margins for candidate CAND in RUN.jsonl.   python byopp.py RUN CAND"""
import json, sys, collections, statistics as S
c = sys.argv[2]; d = collections.defaultdict(list)
for l in open(sys.argv[1]):
    r = json.loads(l)
    if 'm' not in r: continue
    if r['a'] == c: d[r['b']].append(r['m'][0] - r['m'][1])
    elif r['b'] == c: d[r['a']].append(r['m'][1] - r['m'][0])
allf = []
for k, v in sorted(d.items()):
    if k != 'xtb_ridge4': allf += v
    print('%s vs %-11s n=%d margin %+.1fk ± %.1fk wins %d' % (c, k, len(v), S.mean(v)/1e3, S.stdev(v)/len(v)**.5/1e3, sum(x > 0 for x in v)))
if allf: print('field total wins %d/%d margin %+.1fk' % (sum(x > 0 for x in allf), len(allf), S.mean(allf)/1e3))
