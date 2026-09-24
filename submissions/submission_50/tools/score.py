import json, sys, collections
OURS = set(sys.argv[1].split(','))
sys.argv = sys.argv[1:]
rows = [json.loads(l) for f in sys.argv[1:] for l in open(f)]
errs = [r for r in rows if 'error' in r]
res = collections.defaultdict(list)
for r in rows:
    if 'error' in r: continue
    if r['a'] in OURS: c, o, mg = r['a'], r['b'], r['m'][0] - r['m'][1]
    else: c, o, mg = r['b'], r['a'], r['m'][1] - r['m'][0]
    res[(c, o)].append(mg)
cands = sorted({c for c, _ in res}); opps = sorted({o for _, o in res})
print('errors', len(errs))
print('%-7s' % '', ''.join('%18s' % o for o in opps), '%18s' % 'ALL')
for c in cands:
    line = '%-7s' % c; allm = []
    for o in opps:
        v = res.get((c, o), []); allm += v
        line += '%18s' % (f"{sum(x>0 for x in v)}/{len(v)} {sum(v)/max(1,len(v)):+6.0f}" if v else '-')
    line += '%18s' % f"{sum(x>0 for x in allm)}/{len(allm)} {sum(allm)/max(1,len(allm)):+6.0f}"
    print(line)
