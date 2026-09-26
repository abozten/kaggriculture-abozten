"""Fit the reactor: DSM's daily decisions as a function of the hour-0 state (scratch/dsm_bc/rows.jsonl).

    python submissions/submission_52/tools/fit_reactor.py [ROWS.jsonl] [--cv] [--fset struct|px|all]

One gradient-boosted regressor per decision (grouped 5-fold CV by game with --cv), exported as plain
trees to src/reactor_params.json so the agent evaluates them without sklearn.
Feature sets: struct = day, cash, land, own/rival tile composition, shed animals, seeds, shops;
px adds market prices (prices carry the rival's supply, but also act as clocks in DSM's own worlds).
"""
import json, os, sys
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import GroupKFold

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(HERE, '..', 'src', 'reactor_params.json')
TARGETS = ['PLANT_STRAWBERRY', 'PLANT_TOMATO', 'PLANT_CARROT', 'PLANT_MELON', 'PLANT_WHEAT',
           'BUY_ANIMAL_COW', 'BUY_ANIMAL_SHEEP', 'BUY_ANIMAL_GOOSE', 'LAND', 'HIRE']
CROPS = ['WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON']
TILES = CROPS + ['EMPTY', 'LOCKED', 'WEED', 'COOP0', 'PASTURE0', 'GOOSE', 'COW', 'SHEEP']
SHOPS = ['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP',
         'YARN_STORE']
PRODUCTS = CROPS + ['EGG', 'MILK', 'WOOL', 'FERTILIZER']


def feature_names(fset):
    f = ['day', 'money', 'opp_money', 'quads', 'opp_quads']
    f += ['me_n_' + t for t in TILES] + ['op_n_' + t for t in TILES]
    f += ['me_age_' + c for c in CROPS]
    f += ['shed_' + a for a in ('GOOSE', 'COW', 'SHEEP')] + ['seed_' + c for c in CROPS]
    f += ['shop_' + s for s in SHOPS]
    if fset in ('px', 'all'):
        f += ['px_' + p for p in PRODUCTS]
    if fset == 'all':
        f += ['inv_' + p for p in PRODUCTS]
    return f


def target(r, t):
    y = r['y']
    if t == 'LAND':
        return sum(v for k, v in y.items() if k.startswith('LAND_'))
    return y.get(t, 0)


def r2(y, p):
    return 1 - ((y - p) ** 2).sum() / max(((y - y.mean()) ** 2).sum(), 1e-9)


def model():
    return GradientBoostingRegressor(n_estimators=250, max_depth=4, learning_rate=0.06, subsample=0.8,
                                     min_samples_leaf=20, random_state=0)


def export(m, names):
    trees = []
    for est in m.estimators_[:, 0]:
        t = est.tree_
        trees.append(dict(f=t.feature.tolist(), th=[round(v, 6) for v in t.threshold.tolist()],
                          l=t.children_left.tolist(), r=t.children_right.tolist(),
                          v=[round(float(v[0][0]), 6) for v in t.value]))
    init = float(m.init_.constant_[0][0]) if hasattr(m.init_, 'constant_') else float(m._raw_predict_init(np.zeros((1, len(names))))[0][0])
    return dict(init=init, lr=m.learning_rate, trees=trees)


def main():
    fset = sys.argv[sys.argv.index('--fset') + 1] if '--fset' in sys.argv else 'struct'
    args = [a for a in sys.argv[1:] if not a.startswith('--') and a != fset]
    path = args[0] if args else os.path.join(ROOT, 'scratch', 'dsm_bc', 'rows.jsonl')
    rows = []
    for line in open(path, encoding='utf-8'):
        g = json.loads(line)
        if g['match']:
            rows += [r for r in g['rows'] if r['x']['day'] < 29]
    names = feature_names(fset)
    X = np.array([[r['x'].get(k, 0) for k in names] for r in rows], dtype=float)
    groups = np.array([r['ep'] for r in rows])
    print(f'{len(set(groups))} games, {len(rows)} seat-days, fset={fset}, {len(names)} features', flush=True)
    params = dict(features=names, fset=fset, models={})
    for t in TARGETS:
        y = np.array([target(r, t) for r in rows], dtype=float)
        if '--cv' in sys.argv:
            p = np.zeros_like(y)
            for tr, te in GroupKFold(5).split(X, y, groups):
                p[te] = model().fit(X[tr], y[tr]).predict(X[te])
            pr = np.clip(np.round(p), 0, None)
            print(f'{t:20s} mean {y.mean():6.2f}  CV R2 {r2(y, p):.3f}  rounded R2 {r2(y, pr):.3f}  '
                  f'sum pred/true {p.sum() / max(y.sum(), 1):.3f}', flush=True)
        m = model().fit(X, y)
        params['models'][t] = export(m, names)
        ok = np.allclose(predict(params['models'][t], X[:200]), m.predict(X[:200]), atol=1e-4)
        assert ok, f'export mismatch for {t}'
    if '--cv' not in sys.argv or '--save' in sys.argv:
        with open(OUT, 'w') as fh:
            json.dump(params, fh, separators=(',', ':'))
        print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB')


def predict(mp, X):
    out = []
    for x in X:
        s = mp['init']
        for t in mp['trees']:
            i = 0
            while t['l'][i] != -1:
                i = t['l'][i] if x[t['f'][i]] <= t['th'][i] else t['r'][i]
            s += mp['lr'] * t['v'][i]
        out.append(s)
    return np.array(out)


if __name__ == '__main__':
    main()
