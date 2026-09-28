"""Sub 67 DSM behavioural clone agent. Needs feat.py, net.py and WEIGHTS (dict of arrays) in scope.

Switches (module globals, set by build.py): STYLE (DSM submission slot), MASK (argmax over legal ops only),
COORD (units choose in engine order against a working copy of the farm, so two units never claim the same
fertilizer / harvest / feed / care / tile, and wasteful ops such as re-fertilizing are masked).
"""
import numpy as np

import feat as F
from net import NpNet

STYLE = 14
MASK = 1
COORD = 1
SHED_CAP = 100
TAU = None          # per market key threshold on P(count>0); None = argmax
DUMP_FROM = 714     # from this step: sell all shed stock, no buys
_NET = None


def _tile(farm, x, y):
    return farm['tiles'][y][x]


def legal(obs, u, pos, inv, seeds_left, tiles=None, shed=None):
    """bool [NV]: ops that are not engine no-ops for this unit (PASS always legal).
    tiles / shed: working copies that already include the effects of earlier units this turn (COORD)."""
    me = obs['player']
    farm = obs['farms'][me]
    day = int(obs['day'])
    if shed is None:
        shed = obs['private'].get('shed') or {}
    x, y = pos
    t = (tiles or farm['tiles'])[y][x]
    ok = np.zeros(F.NV, bool)
    ok[F.VI['PASS']] = True
    ok[F.VI['NORTH']] = y > 0
    ok[F.VI['SOUTH']] = y < 9
    ok[F.VI['WEST']] = x > 0
    ok[F.VI['EAST']] = x < 9
    adj = (x, y) in F.SHED
    held = sum(v for v in (inv or {}).values())
    ok[F.VI['DROP']] = adj and held > 0
    if COORD and adj and held > max(0, SHED_CAP - sum(shed.values())):
        ok[F.VI['DROP']] = False     # overflow would be discarded; PLACE clamps to the room left instead
    for v, k in F.VI.items():
        p = v.split()
        if p[0] == 'PICKUP':
            ok[k] = adj and (shed.get(p[1], 0) or 0) > 0
        elif p[0] == 'PLACE':
            if p[1] in F.ANIMALS:
                ok[k] = (inv or {}).get(p[1], 0) > 0 and isinstance(t, dict) and 'animal' not in t and \
                    t.get('kind') == ('COOP' if p[1] == 'GOOSE' else 'PASTURE')
            else:
                ok[k] = adj and (inv or {}).get(p[1], 0) > 0
    if t == 'LOCKED':
        return ok
    plant = isinstance(t, dict) and t.get('kind') == 'PLANT'
    animal = isinstance(t, dict) and 'animal' in t
    for c in F.CROPS:
        ok[F.VI['PLANT ' + c]] = t is None and seeds_left.get(c, 0) > 0
    ok[F.VI['WATER']] = plant and not t.get('watered_today')
    if plant:
        ok[F.VI['HARVEST']] = t.get('yield_units', 0) > 0 and day - t['planted_day'] >= F.FIRST[t['crop']]
    elif animal:
        ok[F.VI['HARVEST']] = t.get('yield_units', 0) > 0
    ok[F.VI['FERTILIZE']] = plant and (inv or {}).get('FERTILIZER', 0) > 0
    if COORD and plant and t.get('fertilized_until_day', -1) >= day + 2:
        ok[F.VI['FERTILIZE']] = False    # would burn a fertilizer without extending the boost
    ok[F.VI['DIG']] = t is not None and not animal
    ok[F.VI['BUILD_COOP']] = t is None
    ok[F.VI['BUILD_PASTURE']] = t is None
    ok[F.VI['FEED']] = animal and not t.get('fed_today') and (inv or {}).get('WHEAT', 0) > 0
    ok[F.VI['COLLECT_FERTILIZER']] = animal and bool(t.get('fertilizer_available'))
    ok[F.VI['CARE']] = animal and not t.get('cared_today')
    return ok


def _clone(tiles):
    return [[dict(t) if isinstance(t, dict) else t for t in row] for row in tiles]


def _apply(tiles, shed, inv, pos, a, day):
    """mirror of the engine's _apply_unit_action for the state later units can see (tile, shed, own inventory)"""
    x, y = pos
    t = tiles[y][x]
    op = a[0]
    if op == 'DROP':
        for it, n in list(inv.items()):
            take = min(n, max(0, SHED_CAP - sum(shed.values())))
            if take > 0:
                shed[it] = shed.get(it, 0) + take
            del inv[it]
    elif op == 'PICKUP':
        n = min(int(a[2]), shed.get(a[1], 0))
        if n > 0:
            shed[a[1]] -= n
            inv[a[1]] = inv.get(a[1], 0) + n
    elif op == 'PLACE':
        if a[1] in F.ANIMALS and isinstance(t, dict) and 'animal' not in t:
            if inv.get(a[1], 0) > 0:
                inv[a[1]] -= 1
                tiles[y][x] = {'kind': t.get('kind'), 'animal': a[1], 'placed_day': day, 'yield_units': 0,
                               'fed_today': False, 'cared_today': False, 'fertilizer_available': False}
        elif (x, y) in F.SHED:
            n = min(int(a[2]), inv.get(a[1], 0), max(0, SHED_CAP - sum(shed.values())))
            if n > 0:
                inv[a[1]] -= n
                shed[a[1]] = shed.get(a[1], 0) + n
    elif t == 'LOCKED':
        return
    elif op == 'PLANT':
        tiles[y][x] = {'kind': 'PLANT', 'crop': a[1], 'planted_day': day, 'watered_today': False, 'yield_units': 0,
                       'fertilized_until_day': -1}
    elif op == 'WATER':
        t['watered_today'] = True
    elif op == 'HARVEST':
        if t.get('kind') == 'PLANT':
            inv[t['crop']] = inv.get(t['crop'], 0) + t.get('yield_units', 0)
            if t['crop'] not in ('TOMATO', 'STRAWBERRY'):
                tiles[y][x] = None
            else:
                t['yield_units'] = 0
        else:
            t['yield_units'] = 0
    elif op == 'FERTILIZE':
        inv['FERTILIZER'] = inv.get('FERTILIZER', 0) - 1
        t['fertilized_until_day'] = max(t.get('fertilized_until_day', -1), day + 2)
    elif op == 'DIG':
        tiles[y][x] = None
    elif op == 'BUILD_COOP':
        tiles[y][x] = {'kind': 'COOP'}
    elif op == 'BUILD_PASTURE':
        tiles[y][x] = {'kind': 'PASTURE'}
    elif op == 'FEED':
        inv['WHEAT'] = inv.get('WHEAT', 0) - 1
        t['fed_today'] = True
    elif op == 'COLLECT_FERTILIZER':
        t['fertilizer_available'] = False
        inv['FERTILIZER'] = inv.get('FERTILIZER', 0) + 1
    elif op == 'CARE':
        t['cared_today'] = True


def act(obs):
    global _NET
    if _NET is None:
        _NET = NpNet(WEIGHTS)
    grid, g, units = F.encode(obs, STYLE)
    ul, ml = _NET.forward(grid, g, units)
    me = obs['player']
    farm = obs['farms'][me]
    invs = obs['private'].get('inventories') or []
    seeds_left = dict(obs['private'].get('seeds') or {})
    pos = [tuple(farm['farmer'])] + [tuple(p) for p in (farm.get('hands') or [])]
    day = int(obs['day'])
    wt = _clone(farm['tiles']) if COORD else None
    ws = dict(obs['private'].get('shed') or {}) if COORD else None
    acts = []
    for u, p in enumerate(pos):
        inv = invs[u] if u < len(invs) else {}
        logit = ul[u].copy()
        if MASK:
            logit[~legal(obs, u, p, inv, seeds_left, wt, ws)] = -1e9
        k = int(logit.argmax())
        a = F.token_action(k, inv)
        if a[0] == 'PLANT':
            if seeds_left.get(a[1], 0) > 0:
                seeds_left[a[1]] -= 1
            else:
                a = ['PASS']
        if COORD and a[0] not in ('PASS', 'NORTH', 'SOUTH', 'EAST', 'WEST'):
            _apply(wt, ws, dict(inv or {}), p, a, day)
        acts.append(a)
    shed = dict(obs['private'].get('shed') or {})
    for u, a in enumerate(acts):     # goods delivered this turn can be sold this turn (units act before the market)
        if tuple(pos[u]) not in F.SHED:
            continue
        inv = invs[u] if u < len(invs) else {}
        if a[0] == 'DROP':
            for it, n in (inv or {}).items():
                shed[it] = shed.get(it, 0) + n
        elif a[0] == 'PLACE' and a[1] in F.PRODUCTS:
            shed[a[1]] = shed.get(a[1], 0) + min(int(a[2]), (inv or {}).get(a[1], 0))
    if int(obs.get('step', 0) or 0) >= DUMP_FROM:
        market = [['SELL', p, int(shed[p])] for p in F.PRODUCTS if (shed.get(p, 0) or 0) > 0][:10]
    else:
        if TAU is None:
            cls = ml.argmax(1)
        else:
            e = np.exp(ml - ml.max(1, keepdims=True))
            pr = e / e.sum(1, keepdims=True)
            cls = np.where(1 - pr[:, 0] > np.array(TAU), 1 + pr[:, 1:].argmax(1), 0)
        market = F.market_orders(cls, shed)
    return {'farmer': acts[0], 'hands': acts[1:], 'market': market}


def agent(obs, config=None):
    try:
        return act(obs)
    except Exception:
        return {'farmer': ['PASS'], 'hands': [], 'market': []}
