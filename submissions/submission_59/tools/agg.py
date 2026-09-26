"""Aggregate candidate-vs-base games: python agg.py RUN.jsonl BASE [group_by_prefix]"""
import json, sys, statistics as S, collections
base = sys.argv[2]
by = collections.defaultdict(list)
for l in open(sys.argv[1]):
    r = json.loads(l)
    if 'error' in r: print('ERR', r['a'], r['b'], r['error'][-200:]); continue
    if r['a'] == base: cand, cs = r['b'], 1
    elif r['b'] == base: cand, cs = r['a'], 0
    else: continue
    by[cand].append((r['m'][cs], r['m'][1 - cs]))
allm = []
for c, v in sorted(by.items()):
    mg = [a - b for a, b in v]; allm += mg
    se = S.stdev(mg) / len(mg) ** .5 if len(mg) > 1 else 0
    print('%-22s n=%3d own %6.1fk base %6.1fk margin %+6.1fk ± %.1fk wins %d' % (c, len(v), S.mean(a for a, b in v) / 1e3, S.mean(b for a, b in v) / 1e3, S.mean(mg) / 1e3, se / 1e3, sum(m > 0 for m in mg)))
if len(by) > 1:
    print('ALL n=%d margin %+.1fk wins %d' % (len(allm), S.mean(allm) / 1e3, sum(m > 0 for m in allm)))
