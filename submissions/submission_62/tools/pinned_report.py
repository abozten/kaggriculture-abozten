#!/usr/bin/env python3
"""Paired report of a pinned sweep: variant minus base per official game.

    python submissions/submission_62/tools/pinned_report.py OUT.jsonl
"""
import collections, json, statistics as S, sys

rows = [json.loads(l) for l in open(sys.argv[1])]
M = collections.defaultdict(dict)
bad = 0
for r in rows:
    if 'margin' not in r:
        bad += 1; continue
    M[r['ep']][r['v']] = r
exact = sum(1 for x in M.values() if 'base' in x and x['base']['margin'] == x['base']['rec_margin'])
print('games', len(M), 'errors', bad, 'base exact', exact)
for v in sorted({v for x in M.values() for v in x} - {'base'}):
    eps = [e for e, x in M.items() if v in x and 'base' in x]
    d = [M[e][v]['margin'] - M[e]['base']['margin'] for e in eps]
    ch = [(M[e][v]['margin'] - M[e]['base']['margin'], e) for e in eps if M[e][v]['margin'] != M[e]['base']['margin']]
    se = S.stdev(d) / len(d) ** .5 if len(d) > 1 else 0
    fl = sum(M[e][v]['margin'] > 0 >= M[e]['base']['margin'] for e in eps)
    fo = sum(M[e]['base']['margin'] > 0 >= M[e][v]['margin'] for e in eps)
    print('%-8s n=%d  d margin %+.0f ± %.0f  changed %d  flips +%d/-%d' % (v, len(d), S.mean(d), se, len(ch), fl, fo))
    for dd, e in sorted(ch):
        b = M[e]['base']
        print('    %+7.0f  ep %d %-20s base %7.0f -> %7.0f  own %+.0f  rival %+.0f' % (
            dd, e, b['rival'][:20], b['margin'], M[e][v]['margin'], M[e][v]['own'] - b['own'], M[e][v]['rival_money'] - b['rival_money']))
