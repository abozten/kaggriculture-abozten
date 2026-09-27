"""Reactor: DSM's daily plan decisions predicted from the hour-0 state (tools/fit_reactor.py).

At hour 0 of every day farm.py asks for today's premium plantings and animal buys. The models were
fitted on 915 DSM games (scratch/dsm_bc/rows.jsonl) with structural features only: day, cash, land,
own/rival tile composition, shed animals, seeds and the unlocked shops, so the shop reactions (sheep
for a yarn store, strawberries for berry shops, carrots for a pet cafe, tomatoes for pizza) come from
the shops actually drawn. Fractional daily predictions accumulate so steady small rates still plant.
"""
import json, os
from collections import Counter

CROPS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON')
EVENTS = {'PLANT_STRAWBERRY': ('crop', 'STRAWBERRY'), 'PLANT_TOMATO': ('crop', 'TOMATO'),
          'PLANT_CARROT': ('crop', 'CARROT'), 'PLANT_MELON': ('crop', 'MELON'),
          'BUY_ANIMAL_COW': ('animal', 'COW'), 'BUY_ANIMAL_SHEEP': ('animal', 'SHEEP'),
          'BUY_ANIMAL_GOOSE': ('animal', 'GOOSE')}
_PARAMS = None


def params():
    global _PARAMS
    if _PARAMS is None:
        path = os.environ.get('SUB52_REACTOR_PARAMS') or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                      'reactor_params.json')
        with open(path) as fh:
            _PARAMS = json.load(fh)
    return _PARAMS


def _tile_key(t):
    if t is None:
        return 'EMPTY'
    if t == 'LOCKED':
        return 'LOCKED'
    k = t.get('kind')
    if k == 'PLANT':
        return t.get('crop')
    if k == 'WEED':
        return 'WEED'
    if k in ('COOP', 'PASTURE'):
        return t.get('animal') or ('COOP0' if k == 'COOP' else 'PASTURE0')
    return str(k)


def _composition(farm, day, pre, f):
    for row in farm['tiles']:
        for t in row:
            k = 'n_' + _tile_key(t)
            f[pre + k] = f.get(pre + k, 0) + 1
            if isinstance(t, dict) and t.get('kind') == 'PLANT':
                k = pre + 'age_' + t['crop']
                f[k] = f.get(k, 0) + day - t['planted_day']


def features(obs):
    """scratch/dsm_bc/extract.py features() on a live observation."""
    seat, day = obs['player'], obs['day']
    me, op = obs['farms'][seat], obs['farms'][1 - seat]
    pv = obs['private']
    f = dict(day=day, seat=seat, money=me['money'], opp_money=op['money'],
             quads=len(me['unlocked_quadrants']), opp_quads=len(op['unlocked_quadrants']))
    for k, v in (pv.get('shed') or {}).items():
        f['shed_' + k] = v
    for k, v in (pv.get('seeds') or {}).items():
        f['seed_' + k] = v
    for p, v in (obs['market'].get('prices') or {}).items():
        f['px_' + p] = v
    for p, v in (obs['market'].get('inventory') or {}).items():
        f['inv_' + p] = v
    for s, v in Counter(obs['town']['unlocked_shops']).items():
        f['shop_' + s] = v
    _composition(me, day, 'me_', f)
    _composition(op, day, 'op_', f)
    return f


def _eval(mp, x):
    s = mp['init']
    lr = mp['lr']
    for t in mp['trees']:
        i = 0
        left, feat, th = t['l'], t['f'], t['th']
        while left[i] != -1:
            i = left[i] if x[feat[i]] <= th[i] else t['r'][i]
        s += lr * t['v'][i]
    return s


def predict(obs):
    """{target: expected count today} for every fitted decision."""
    p = params()
    f = features(obs)
    x = [float(f.get(k, 0)) for k in p['features']]
    return {t: max(0.0, _eval(mp, x)) for t, mp in p['models'].items()}


SHOPS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP',
         'YARN_STORE')
CF_DRAWS = int(os.environ.get('SUB52_REACTOR_DRAWS', 24))


def predict_delta(obs, ahead=0):
    """{target: prediction with our shops - mean prediction over random shop draws of the same count},
    on the same state: DSM's reaction to these particular shops, with the state's own bias cancelled."""
    import random
    p = params()
    f = features(obs)
    names = p['features']
    si = [names.index('shop_' + s) for s in SHOPS]
    x = [float(f.get(k, 0)) for k in names]
    x[names.index('day')] += ahead
    k = int(sum(x[i] for i in si))
    real = {t: _eval(mp, x) for t, mp in p['models'].items()}
    if k == 0:
        return {t: 0.0 for t in real}
    rng = random.Random(obs['day'] * 7919 + k)
    mean = {t: 0.0 for t in real}
    for _ in range(CF_DRAWS):
        xc = list(x)
        for i in si:
            xc[i] = 0.0
        for _ in range(k):
            xc[si[rng.randrange(len(SHOPS))]] += 1.0
        for t, mp in p['models'].items():
            mean[t] += _eval(mp, xc) / CF_DRAWS
    return {t: real[t] - mean[t] for t in real}


WINDOW = int(os.environ.get('SUB52_REACTOR_WINDOW', 1))
# plan search (PLAN.md §11): SUB52_THETA g_<WHAT> scales the shop-specific delta, f_<WHAT> the full prediction
_TH = dict(kv.split(':', 1) for kv in os.environ.get('SUB52_THETA', '').split(',') if kv)
GAIN = {k[2:]: float(v) for k, v in _TH.items() if k.startswith('g_')}
FULL_GAIN = {k[2:]: float(v) for k, v in _TH.items() if k.startswith('f_')}


def decide_delta(obs, acc, kinds, neg=False):
    """Shop-specific changes [(day, type, what, n)] for the reveal day and the next WINDOW-1 days, all
    predicted from the reveal-day state (daily re-prediction on our lagging state runs away):
    n > 0 adds events; with neg, n < 0 cancels base ones."""
    out = []
    pred = {}
    for j in range(WINDOW):
        for d_, typ, what, n in _delta_day(obs, acc, kinds, neg, j, pred):
            out.append((obs['day'] + j, typ, what, n))
    return out, pred


def _delta_day(obs, acc, kinds, neg, ahead, log):
    pred = predict_delta(obs, ahead)
    for t, v in pred.items():
        log[t] = log.get(t, 0.0) + v
    out = []
    for t, (typ, what) in EVENTS.items():
        if what not in kinds:
            continue
        v = acc.get(t, 0.0) + GAIN.get(what, 1.0) * pred.get(t, 0.0)
        if not neg:
            v = max(0.0, v)                                  # negative reactions only cancel pending positives
        n = int(v + 0.5) if v >= 0 else -int(-v + 0.5)
        acc[t] = v - n
        if n:
            out.append((None, typ, what, n))
    return out


def decide(obs, acc):
    """Today's events [(type, what, n)]; acc carries each target's fractional remainder across days."""
    pred = predict(obs)
    out = []
    for t, (typ, what) in EVENTS.items():
        v = acc.get(t, 0.0) + FULL_GAIN.get(what, 1.0) * pred.get(t, 0.0)
        n = int(v + 0.5)
        acc[t] = v - n
        if n > 0:
            out.append((typ, what, n))
    return out, pred
