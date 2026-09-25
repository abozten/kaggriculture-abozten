"""Paired report of oracle_delivery output.  python tools/oracle_report.py runs/oracle1.jsonl"""
import json, sys, collections, statistics as S
rows = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
err = [r for r in rows if 'error' in r]
g = {(r['opp'], r['seed'], r['seat'], r['var']): r for r in rows if 'error' not in r}
print(len(rows), 'rows', len(err), 'errors')
for var in sorted({k[3] for k in g if k[3] != "base"}):
    per = collections.defaultdict(lambda: [[], [], 0, 0])
    for (o, s, seat, v), r in g.items():
        if v != var or (o, s, seat, 'base') not in g: continue
        b = g[(o, s, seat, 'base')]
        x = per[o]; x[0].append(r['margin'] - b['margin']); x[1].append(r['own'] - b['own']); x[2] += r['margin'] > 0; x[3] += b['margin'] > 0
    allm = [m for x in per.values() for m in x[0]]; allo = [m for x in per.values() for m in x[1]]
    se = lambda v: S.stdev(v) / len(v) ** .5 if len(v) > 1 else 0
    print('%s vs base: margin %+.0f ± %.0f, own %+.0f ± %.0f, n=%d, wins %d -> %d' % (var, S.mean(allm), se(allm), S.mean(allo), se(allo), len(allm), sum(x[3] for x in per.values()), sum(x[2] for x in per.values())))
    for o, x in sorted(per.items()):
        print('   %-15s margin %+6.0f ± %4.0f  own %+6.0f  wins %2d -> %2d (n=%d)' % (o, S.mean(x[0]), se(x[0]), S.mean(x[1]), x[3], x[2], len(x[0])))
