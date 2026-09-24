"""Paired comparison of two candidates from tools/leaks.py runs (same opponents, seeds, seats).

    python tools/leaks_paired.py BASE_CAND BASE.jsonl[,more] NEW_CAND NEW.jsonl[,more]
"""
import collections, json, math, sys


def load(cand, files):
    out = {}
    for f in files.split(','):
        for l in open(f):
            r = json.loads(l)
            if 'error' in r:
                continue
            for k in (0, 1):
                if (r['a'], r['b'])[k] == cand:
                    opp = (r['b'], r['a'])[k]
                    rec = r['rec'][k]
                    out[(opp, r['seed'], k)] = (r['m'][k], r['m'][k] - r['m'][1 - k], sum(rec['overflow'].values()),
                                                sum(rec['floor'].values()))
    return out


a = load(sys.argv[1], sys.argv[2]); b = load(sys.argv[3], sys.argv[4])
keys = sorted(set(a) & set(b))
n = len(keys)
d_own = [b[k][0] - a[k][0] for k in keys]; d_mar = [b[k][1] - a[k][1] for k in keys]
se = lambda xs: (sum((x - sum(xs) / len(xs)) ** 2 for x in xs) / max(1, len(xs) - 1) / len(xs)) ** 0.5
print(f'{sys.argv[3]} vs {sys.argv[1]}: n={n}  own {sum(d_own)/n:+.0f} ± {se(d_own):.0f}  margin {sum(d_mar)/n:+.0f} ± {se(d_mar):.0f}')
print(f'  wins {sum(a[k][1] > 0 for k in keys)} -> {sum(b[k][1] > 0 for k in keys)}  changed games {sum(1 for x in d_own if x)}')
print(f'  overflow/game {sum(a[k][2] for k in keys)/n:.1f} -> {sum(b[k][2] for k in keys)/n:.1f}   floor/game {sum(a[k][3] for k in keys)/n:.1f} -> {sum(b[k][3] for k in keys)/n:.1f}')
by = collections.defaultdict(list)
for k, x, y in zip(keys, d_own, d_mar):
    by[k[0]].append((x, y, a[k][1] > 0, b[k][1] > 0))
for o, v in sorted(by.items()):
    print(f'  vs {o:12s} n{len(v):3d} own {sum(x for x, *_ in v)/len(v):+6.0f} margin {sum(y for _, y, *_ in v)/len(v):+6.0f} wins {sum(w for *_, w, _ in v)}->{sum(w for *_, w in v)}')
