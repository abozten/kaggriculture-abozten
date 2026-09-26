"""Rank variants by paired margin vs base over worlds that have all variants: python tools/rank.py OUT.jsonl [filter_rival_substr]"""
import json, sys, collections, statistics as S
R = [json.loads(l) for l in open(sys.argv[1])]
flt = sys.argv[2] if len(sys.argv) > 2 else None
W = collections.defaultdict(dict)
for r in R:
    if 'margin' in r and (not flt or flt in r['rival']):
        W[r['world']][r['variant']] = r
cnt = collections.Counter(v for w in W.values() for v in w)
vs = sorted(v for v in cnt if cnt[v] >= 0.9 * len(W))
full = [w for w in W if all(v in W[w] for v in vs)]
print('worlds', len(W), 'complete', len(full), 'base wins', sum(W[w]['base']['margin'] > 0 for w in full))
rows = []
for v in vs:
    if v == 'base': continue
    d = [W[w][v]['margin'] - W[w]['base']['margin'] for w in full]
    o = [W[w][v]['own'] - W[w]['base']['own'] for w in full]
    wins = sum(W[w][v]['margin'] > 0 for w in full)
    rows.append((S.mean(d), v, S.stdev(d) / len(d) ** .5 if len(d) > 1 else 0, S.mean(o), wins))
for m, v, se, o, wn in sorted(rows, reverse=True)[:40]:
    print('%-8s dM %+7.0f ± %4.0f  dOwn %+7.0f  wins %d' % (v, m, se, o, wn))
if full:
    best = [max(W[w][v]['margin'] for v in vs) - W[w]['base']['margin'] for w in full]
    print('oracle %+.0f  oracle wins %d' % (S.mean(best), sum(max(W[w][v]['margin'] for v in vs) > 0 for w in full)))
