#!/usr/bin/env python3
"""Fit a non-clone route policy on the pinned top-team bench, cross-validated; test on sub 58's own
non-clone games (never used in fitting).

    python tools/fit_nc.py [lam=4] [write=NAME]

Policies (all route only among tapes in the bench; base = sub 58's table):
  single:T      one tape T in every non-clone world
  pair          best tape per first-two-shop pair (fallback to best single)
  ridge         per-tape ridge on [shop counts of the first two shops, rival day-6 features]
CV folds group both seats of a replay and are split by rival team (leave-team-group-out), so a
policy must generalize to teams it has not seen.
"""
import json, sys, collections, random, statistics as S
import numpy as np

SHOPS = ['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP', 'YARN_STORE']
RF = ['WHEAT', 'STRAWBERRY', 'MELON', 'GOOSE', 'COW', 'SHEEP', 'quads', 'money']
args = dict(a.split('=') for a in sys.argv[1:])
LAM = float(args.get('lam', 4))


def load(res, feats):
    F = json.load(open(feats, encoding='utf-8'))
    W = collections.defaultdict(dict)
    for l in open(res):
        r = json.loads(l)
        if 'margin' in r:
            W[r['world']][r['variant']] = r['margin']
    return W, F


def x_of(f, rival_feats=True):
    s = f['shops']
    v = [1.0] + [float(s.count(k)) for k in SHOPS]
    if rival_feats:
        v += [f[k] / (1000.0 if k == 'money' else 1.0) for k in RF]
    return np.array(v)


def pair(f):
    return '|'.join(f['shops'])


def fit(worlds, W, F, vs, kind, rf=True):
    if kind.startswith('single:'):
        return lambda f: kind[7:]
    d = {v: np.array([W[w][v] - W[w]['base'] for w in worlds]) for v in vs}
    best_single = max(vs, key=lambda v: d[v].mean())
    if kind == 'pair':
        by = collections.defaultdict(list)
        for i, w in enumerate(worlds):
            by[pair(F[w])].append(i)
        tab = {p: max(vs, key=lambda v: d[v][ix].mean()) for p, ix in by.items() if len(ix) >= 3}
        return lambda f: tab.get(pair(f), best_single)
    if kind == 'ridge':
        X = np.stack([x_of(F[w], rf) for w in worlds])
        mu, sd = X.mean(0), X.std(0) + 1e-9
        mu[0], sd[0] = 0, 1
        Z = (X - mu) / sd
        B = {}
        for v in vs:
            A = Z.T @ Z + LAM * len(worlds) / 100.0 * np.eye(Z.shape[1]); A[0, 0] -= LAM * len(worlds) / 100.0
            B[v] = np.linalg.solve(A, Z.T @ d[v])
        return lambda f: max(vs + ['base'], key=lambda v: 0.0 if v == 'base' else float(((x_of(f, rf) - mu) / sd) @ B[v]))
    raise ValueError(kind)


def evaluate(pol, worlds, W, F):
    g = [W[w][pol(F[w])] - W[w]['base'] for w in worlds]
    wins = sum(W[w][pol(F[w])] > 0 for w in worlds)
    return S.mean(g), (S.stdev(g) / len(g) ** .5 if len(g) > 1 else 0), wins


if __name__ == '__main__':
    W, F = load('runs/top_rf.jsonl', 'runs/top_feats.json')
    cnt = collections.Counter(v for w in W.values() for v in w)
    vs = sorted(v for v in cnt if cnt[v] >= 0.9 * len(W) and v != 'base')
    worlds = [w for w in W if all(v in W[w] for v in vs + ['base']) and w in F]
    teams = sorted({F[w]['rival'] for w in worlds})
    rnd = random.Random(1); rnd.shuffle(teams)
    fold_of_team = {t: i % 5 for i, t in enumerate(teams)}
    # a replay's two seats go to the fold of the lower-sorted rival team
    ep_fold = {}
    for w in worlds:
        ep = w.split(':')[0]
        ep_fold[ep] = min(ep_fold.get(ep, 9), fold_of_team[F[w]['rival']])
    folds = [[w for w in worlds if ep_fold[w.split(':')[0]] == k] for k in range(5)]
    Wh, Fh = load('runs/nc58_rf.jsonl', 'runs/nc58_feats.json')
    hold = [w for w in Wh if all(v in Wh[w] for v in vs + ['base']) and w in Fh]
    print('bench worlds', len(worlds), 'teams', len(teams), 'fold sizes', [len(f) for f in folds], 'holdout', len(hold),
          'base wins bench %d holdout %d' % (sum(W[w]['base'] > 0 for w in worlds), sum(Wh[w]['base'] > 0 for w in hold)))
    kinds = ['single:rf107', 'single:rf123', 'single:rf120', 'single:rf0', 'single:rf112', 'pair', 'ridge', 'ridge0']
    for kind in kinds:
        k, rf = (kind, True) if kind != 'ridge0' else ('ridge', False)
        cv = []
        for i in range(5):
            tr = [w for j in range(5) if j != i for w in folds[j]]
            pol = fit(tr, W, F, vs, k, rf)
            cv += [W[w][pol(F[w])] - W[w]['base'] for w in folds[i]]
        pol = fit(worlds, W, F, vs, k, rf)
        hm, hs, hw = evaluate(pol, hold, Wh, Fh)
        print('%-14s CV %+6.0f ± %4.0f   holdout %+6.0f ± %4.0f  wins %d/%d' % (kind, S.mean(cv), S.stdev(cv) / len(cv) ** .5, hm, hs, hw, len(hold)))
    if 'write' in args:
        pol = fit(worlds, W, F, vs, 'pair')
        print('write not implemented for ridge; use pair')
