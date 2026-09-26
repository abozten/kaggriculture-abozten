# Paired per-lineage report: hz variants vs sub 62 base (eg2 rows), class-gate bound with split-half selection.
import os, json, collections, statistics as S
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'runs')
BAD = {9970004}                                   # base not reproducible (sub 63 README)
W = collections.defaultdict(dict)
for f in ('eg2.jsonl', 'hz1.jsonl'):
    for l in open(R + '/' + f):
        r = json.loads(l)
        if 'm' not in r or r.get('status', ['DONE', 'DONE']) != ['DONE', 'DONE'] or r['seed'] in BAD:
            continue
        if f == 'eg2.jsonl' and r['a'] not in ('base', 'dM'):
            continue
        W[(r['seed'], r['b'])][r['a']] = r['m'][0] - r['m'][1]
V = ['hz24', 'hz32', 'hz60', 'hz72', 'hzoff']
full = {w: x for w, x in W.items() if 'base' in x and all(v in x for v in V)}
print('complete worlds', len(full))
def ms(d): return (S.mean(d), S.stdev(d) / len(d) ** .5 if len(d) > 1 else 0)
for v in V + ['dM']:
    d = [x[v] - x['base'] for x in full.values() if v in x]
    m, se = ms(d)
    print('%-6s %+6.0f ± %3.0f  changed %3d  flips +%d/-%d' % (v, m, se, sum(z != 0 for z in d),
          sum(x[v] > 0 >= x['base'] for x in full.values()), sum(x['base'] > 0 >= x[v] for x in full.values())))
best = [max(x[v] for v in V + ['base']) - x['base'] for x in full.values()]
print('per-world oracle %+.0f ± %.0f' % ms(best))
by = collections.defaultdict(list)
for (s, o), x in full.items(): by[o].append((s, x))
print('\nlineage      n   base   ' + '  '.join('%6s' % v for v in V))
gate_in, gate_out = [], []
for o, xs in sorted(by.items()):
    print('%-11s %2d %+6.0f  ' % (o, len(xs), S.mean(x['base'] for _, x in xs)) +
          '  '.join('%+6.0f' % S.mean(x[v] - x['base'] for _, x in xs) for v in V))
    # split-half: pick best of base+V on odd seeds, score on even seeds (and vice versa)
    for pick, score in ((1, 0), (0, 1)):
        a = [x for s, x in xs if s % 2 == pick]; b = [x for s, x in xs if s % 2 == score]
        ch = max(['base'] + V, key=lambda v: S.mean(x[v] - x['base'] for x in a))
        gate_out += [x[ch] - x['base'] for x in b]
    ch = max(['base'] + V, key=lambda v: S.mean(x[v] - x['base'] for _, x in xs))
    gate_in += [x[ch] - x['base'] for _, x in xs]
print('\nperfect lineage gate, in-sample   %+.0f ± %.0f' % ms(gate_in))
print('perfect lineage gate, split-half  %+.0f ± %.0f' % ms(gate_out))
