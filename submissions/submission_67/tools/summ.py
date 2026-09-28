"""Summarise gauntlet rows for a candidate: per opponent wins/n and mean margin.
    python submissions/submission_67/tools/summ.py FILE.jsonl CAND"""
import collections, json, statistics as S, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if '"error"' not in l]
c = sys.argv[2]
by = collections.defaultdict(list)
for r in rows:
    if c not in (r['a'], r['b']) or r['a'] == r['b']:
        continue
    i = 0 if r['a'] == c else 1
    by[r['b'] if i == 0 else r['a']].append(r['m'][i] - r['m'][1 - i])
allm = []
for o, m in sorted(by.items()):
    allm += m
    print('%-14s %2d/%2d  %+7.2fk ± %.2fk' % (o, sum(x > 0 for x in m), len(m), S.mean(m) / 1e3, (S.stdev(m) / len(m) ** .5 / 1e3) if len(m) > 1 else 0))
print('%-14s %3d/%3d  %+7.2fk' % ('ALL', sum(x > 0 for x in allm), len(allm), S.mean(allm) / 1e3))
