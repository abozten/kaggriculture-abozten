#!/usr/bin/env python3
"""Paired comparison of our variants vs a base on identical worlds (rg.py / branch.py output).

    python submissions/submission_58/tools/paired.py RUN.jsonl [base=xbase58]

World = (seed, opponent, seat). Reports d margin / d own vs base, wins, and splits by
first-two-shop yarn count and opponent.
"""
import collections, json, math, sys

OURS = ('base58', 'rf', 'tb_', 'xbase58', 'xrf', 'xtb_', 'nr4')


def mse(xs):
    n = len(xs)
    m = sum(xs) / n
    return m, (math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1) / n) if n > 1 else float('nan'))


def main(path, base):
    W = collections.defaultdict(dict)
    for l in open(path, encoding='utf-8'):
        r = json.loads(l)
        if 'm' not in r:
            continue
        seat = 0 if r['a'].startswith(OURS) else 1
        v, opp = (r['a'], r['b']) if seat == 0 else (r['b'], r['a'])
        W[(r['seed'], opp, seat)][v] = dict(margin=r['m'][seat] - r['m'][1 - seat], own=r['m'][seat], shops=r['shops'])
    W = {w: v for w, v in W.items() if base in v}
    vars_ = sorted({k for v in W.values() for k in v} - {base})
    print('worlds', len(W), 'base', base, 'base wins %d/%d' % (sum(v[base]['margin'] > 0 for v in W.values()), len(W)))
    for var in vars_:
        ws = {w: v for w, v in W.items() if var in v}
        d = [v[var]['margin'] - v[base]['margin'] for v in ws.values()]
        do = [v[var]['own'] - v[base]['own'] for v in ws.values()]
        wins = sum(v[var]['margin'] > 0 for v in ws.values()), sum(v[base]['margin'] > 0 for v in ws.values())
        print('\n%-12s n=%d  d margin %+.0f ± %.0f   d own %+.0f ± %.0f   wins %d vs %d' % (var, len(d), *mse(d), *mse(do), *wins))
        for key, fn in (('yarn', lambda w, v: tuple(v[base]['shops'][:2]).count('YARN_STORE')), ('opp', lambda w, v: w[1])):
            g = collections.defaultdict(list)
            for w, v in ws.items():
                g[fn(w, v)].append(v[var]['margin'] - v[base]['margin'])
            print('   by %-5s ' % key + '  '.join('%s: %+.0f±%.0f (n=%d)' % (k, *mse(x), len(x)) for k, x in sorted(g.items()) if len(x) > 1))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'xbase58')
