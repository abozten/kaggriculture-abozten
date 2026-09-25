#!/usr/bin/env python3
"""Analyze forced-route runs (rg.py output): per-world margins of every route vs base58.

    python submissions/submission_58/tools/e1_analyze.py RUN.jsonl [RUN2.jsonl ...]

World = (seed, opponent). Our margin = our money - rival money. Reports route means, the
perfect-foresight bound, the in-sample per-pair bound, and seed-fold cross-validated routers
that only use the first two shops (what the agent knows at step 144).
"""
import collections, json, math, random, sys

SHOPS = ['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP', 'YARN_STORE']


def load(paths):
    W = collections.defaultdict(dict)
    shops = {}
    bad = 0
    for p in paths:
        for l in open(p, encoding='utf-8'):
            r = json.loads(l)
            if 'm' not in r:
                bad += 1; continue
            ours = 0 if (r['a'] == 'base58' or r['a'].startswith('rf') or r['a'].startswith('tb_')) else 1
            v = r['a'] if ours == 0 else r['b']
            opp = r['b'] if ours == 0 else r['a']
            w = (r['seed'], opp)
            W[w][v] = dict(margin=r['m'][ours] - r['m'][1 - ours], own=r['m'][ours], shops=r['shops'])
    return W, bad


def mse(xs):
    n = len(xs)
    if n < 2:
        return (xs[0] if xs else float('nan')), float('nan')
    m = sum(xs) / n
    return m, math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1) / n)


def main(paths):
    W, bad = load(paths)
    W = {w: v for w, v in W.items() if 'base58' in v}
    routes = sorted({k for v in W.values() for k in v if k.startswith('rf')}, key=lambda s: int(s[2:]))
    full = {w: v for w, v in W.items() if all(r in v for r in routes)}
    print('worlds', len(W), 'complete', len(full), 'errors', bad, 'routes', len(routes))
    # CRN check: same shop list across variants in a world
    diff = sum(1 for v in full.values() if len({tuple(x['shops']) for x in v.values()}) > 1)
    print('worlds whose shop list differs across variants:', diff)
    base = [v['base58']['margin'] for v in full.values()]
    print('base margin mean %.0f ± %.0f' % mse(base))
    rows = []
    for r in routes:
        d = [v[r]['margin'] - v['base58']['margin'] for v in full.values()]
        do = [v[r]['own'] - v['base58']['own'] for v in full.values()]
        m, s = mse(d)
        rows.append((m, s, r, mse(do)[0]))
    print('\nroute   d margin vs base58      d own')
    for m, s, r, o in sorted(rows, reverse=True):
        print('%-6s %+7.0f ± %5.0f   %+7.0f' % (r, m, s, o))
    # by first-two-shop yarn count and by opponent
    def pair(v):
        return tuple(v['base58']['shops'][:2])
    for key, fn in (('yarn in first two', lambda w, v: pair(v).count('YARN_STORE')), ('opponent', lambda w, v: w[1])):
        print('\nbest routes by', key)
        g = collections.defaultdict(list)
        for w, v in full.items():
            g[fn(w, v)].append(v)
        for k, vs in sorted(g.items()):
            best = sorted(((mse([v[r]['margin'] - v['base58']['margin'] for v in vs]), r) for r in routes), key=lambda x: -x[0][0])[:5]
            print('  %-12s n=%3d ' % (k, len(vs)) + '  '.join('%s %+.0f±%.0f' % (r, m, s) for (m, s), r in best))
    # bounds
    orc = [max(v[r]['margin'] for r in routes + ['base58']) - v['base58']['margin'] for v in full.values()]
    print('\nperfect foresight (best route per world): %+.0f ± %.0f' % mse(orc))
    bp = collections.defaultdict(list)
    for w, v in full.items():
        bp[pair(v)].append(v)
    ins = []
    for p, vs in bp.items():
        best = max(routes + ['base58'], key=lambda r: sum(v[r]['margin'] for v in vs))
        ins += [v[best]['margin'] - v['base58']['margin'] for v in vs]
    print('in-sample best route per shop pair (overfit bound): %+.0f ± %.0f  (%d pairs seen)' % (mse(ins) + (len(bp),)))
    # cross-validated routers: folds by seed
    seeds = sorted({w[0] for w in full})
    random.Random(1).shuffle(seeds)
    K = 8
    fold = {s: i % K for i, s in enumerate(seeds)}

    def feats(v):
        p = pair(v)
        return [1.0] + [float(p.count(s)) for s in SHOPS]

    def cv(policy_fit, name):
        out = []
        for k in range(K):
            tr = {w: v for w, v in full.items() if fold[w[0]] != k}
            te = {w: v for w, v in full.items() if fold[w[0]] == k}
            pol = policy_fit(tr)
            out += [v[pol(v)]['margin'] - v['base58']['margin'] for v in te.values()]
        print('CV %-40s %+.0f ± %.0f' % (name, *mse(out)))

    def fit_single(tr):
        best = max(routes + ['base58'], key=lambda r: sum(v[r]['margin'] for v in tr.values()))
        return lambda v: best

    def fit_yarn(tr):
        g = collections.defaultdict(list)
        for v in tr.values():
            g[pair(v).count('YARN_STORE')].append(v)
        best = {k: max(routes + ['base58'], key=lambda r: sum(v[r]['margin'] for v in vs)) for k, vs in g.items()}
        return lambda v: best.get(pair(v).count('YARN_STORE'), 'base58')

    def fit_pair(tr, shrink=0):
        g = collections.defaultdict(list)
        for v in tr.values():
            g[pair(v)].append(v)
        best = {}
        for p, vs in g.items():
            sc = {r: sum(v[r]['margin'] - v['base58']['margin'] for v in vs) / (len(vs) + shrink) for r in routes}
            r = max(sc, key=sc.get)
            best[p] = r if sc[r] > 0 else 'base58'
        return lambda v: best.get(pair(v), 'base58')

    def fit_linear(tr, lam=4.0):
        # ridge per route: d_r ~ feats(pair)
        import numpy as np
        X = np.array([feats(v) for v in tr.values()])
        coef = {}
        for r in routes:
            y = np.array([v[r]['margin'] - v['base58']['margin'] for v in tr.values()])
            A = X.T @ X + lam * len(y) / 64 * np.eye(X.shape[1]); A[0, 0] -= lam * len(y) / 64
            coef[r] = np.linalg.solve(A, X.T @ y)

        def pol(v):
            x = np.array(feats(v))
            sc = {r: float(x @ c) for r, c in coef.items()}
            r = max(sc, key=sc.get)
            return r if sc[r] > 0 else 'base58'
        return pol

    cv(fit_single, 'single best route')
    cv(fit_yarn, 'best route by yarn count')
    cv(lambda tr: fit_pair(tr, 0), 'best route per pair')
    cv(lambda tr: fit_pair(tr, 4), 'best route per pair, shrunk')
    for lam in (1.0, 4.0, 16.0):
        cv(lambda tr, lam=lam: fit_linear(tr, lam), 'ridge on first-two shop counts lam=%g' % lam)

    # ---- restricted candidate sets and late (staged) choices among tapes sharing a prefix
    def fit_group(tr, cands, nshops, lam):
        import numpy as np
        def fx(v):
            sh = v['base58']['shops'][:nshops]
            return [1.0] + [float(sh.count(s)) for s in SHOPS]
        X = np.array([fx(v) for v in tr.values()])
        coef = {}
        for r in cands:
            y = np.array([v[r]['margin'] - v['base58']['margin'] for v in tr.values()])
            A = X.T @ X + lam * np.eye(X.shape[1]); A[0, 0] -= lam
            coef[r] = np.linalg.solve(A, X.T @ y)
        return lambda v: max(cands, key=lambda r: float(np.array(fx(v)) @ coef[r]))

    def cv_group(name, cands, nshops, lam, sel=lambda v: True):
        out = []
        for k in range(K):
            tr = {w: v for w, v in full.items() if fold[w[0]] != k and sel(v)}
            te = {w: v for w, v in full.items() if fold[w[0]] == k and sel(v)}
            pol = fit_group(tr, cands, nshops, lam)
            out += [v[pol(v)]['margin'] - v['base58']['margin'] for v in te.values()]
        fixed = {r: mse([v[r]['margin'] - v['base58']['margin'] for v in full.values() if sel(v)])[0] for r in cands}
        print('CV %-46s %+.0f ± %.0f   (fixed: %s)' % (name, *mse(out), ' '.join('%s %+.0f' % kv for kv in sorted(fixed.items(), key=lambda kv: -kv[1])[:4])))

    ny = lambda v: pair(v).count('YARN_STORE') == 0
    fam105 = [r for r in ('rf105', 'rf108', 'rf120', 'rf121', 'rf122', 'rf124') if r in routes]
    fam109 = [r for r in ('rf109', 'rf126', 'rf128') if r in routes]
    top = [r for r in ('rf105', 'rf106', 'rf107', 'rf120', 'rf124', 'rf0', 'rf2', 'rf100') if r in routes]
    print()
    for lam in (8.0, 32.0, 128.0):
        cv_group('non-yarn: top-8 by 2 shops lam=%g' % lam, top, 2, lam, ny)
    for n in (2, 5, 7):
        cv_group('non-yarn: 105 family by first %d shops (d21 split)' % n, fam105, n, 32.0, ny)
    for n in (2, 4):
        cv_group('yarn: 109 family by first %d shops (d12 split)' % n, fam109 + ['rf9'], n, 32.0, lambda v: not ny(v))


if __name__ == '__main__':
    main(sys.argv[1:])
