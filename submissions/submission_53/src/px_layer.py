

# ===========================================================================
# SUBMISSION 53 PX: price forecast + sell/hold controller for premium goods.
#
# The book price depends only on market inventory. Every unit sold stays in the
# book; only the town drain removes units, on a fixed public schedule. So for a
# lot of q units the price it fetches at turn t is fixed by
#
#     L(t) = I_now - drain(now..t) + rival_sales(now..t)
#
# and splitting a lot changes nothing -- only *when* it sells, relative to the
# drain and to the rival's lots, does. The parent sells every lot the turn it
# reaches the shed (RACE horizon 44), and so does the rival lineage, so both
# dump into the same turn at hours 0-1. This layer forecasts L(t) over the next
# _PX_H turns and sells now only the units that fetch at least what they would
# fetch at the best forecast turn:
#
#   * drain   - exact from the unlocked shops, plus the expected drain of the
#               shop unlocks due inside the horizon (1/8 per shop type)
#   * rival   - its executed sales recovered each turn (inventory delta + drain
#               - own sales) and its harvests read off its public tiles give its
#               hidden stock; that stock, the yield standing on its tiles and its
#               animals' / plants' scheduled production are forecast to sell at
#               its next day start (or the same day by courier)
#   * floor   - sales at $1 never enter the book, so a unit whose price is at the
#               floor loses nothing by waiting for a later shop to drain it
#               (off: it measured neutral)
#
# The score is the margin, not our money. Withheld supply lifts the rival's
# price first, so a lot is held only while no rival lot is forecast before its
# planned sale, and it is sold just ahead of that lot (sub 53 gauntlet, paired
# vs sub 50: unrestricted holds +$202 own / -$776 margin; this rule on
# strawberry + wool 46/60 wins, +$512 margin). Milk is left alone: its book
# sits at the floor for days and every hold there paid the rival.
#
# Units are released in full near the season end, and whenever holding would
# crowd the shed.
# ===========================================================================
import math as _px_math

_PX_ITEMS = ('STRAWBERRY', 'WOOL')
_PX_H = 48
_PX_MARGIN = 0.03        # hold only for a forecast gain above this fraction of the sell-now value
_PX_DECAY = 0.002        # per-turn risk discount on a held lot
_PX_FROM = 96
_PX_LAST = 700           # from here on: release everything (parent liquidation follows)
_PX_ROOM = 60            # max non-wheat items (shed + carried) while holding
_PX_FLOOR_HOLD = False
_PX_BEFORE_RIVAL = True   # hold only while no rival lot is due before the planned sale
_PX_RIVAL_MIN = 0.5       # forecast rival units that count as a lot
_PX_FLOOR_LAST = 640
# Rival type. Against a racer (cha22: dumps every lot at the day start) the parent's
# reserved lots are front-run, and selling the whole stock ahead of the racer's
# lot wins (holdout 24/32, +$563 margin); against the herd-safe lineage the same
# dump costs $44-$496. So 'gate' passes the parent through until the rival has
# sold into a book _PX_GATE_N times while we still held the item, before step
# _PX_GATE_BY. By step 480 cha22 does it 3-12 times, sub 50 / herd-safe / pipe16 /
# v57 2-6 times; later everyone collects events, so the gate only arms early.
# Holdout (seeds 8800001+, 8 opponents x 16 seeds x 2 seats), paired vs sub 50:
# 224/256 wins vs 211, vs cha22 22/32 vs 14/32 (+$508 margin), field within noise.
_PX_MODE = 'gate'         # 'probe' | 'withhold' | 'dump' | 'gate'
_PX_WATCH = ('STRAWBERRY', 'MILK', 'WOOL')
_PX_GATE_N = 4
_PX_GATE_FROM = 192
_PX_GATE_BY = 504
_PX_ANIMAL_ITEM = {'COW': 'MILK', 'SHEEP': 'WOOL', 'GOOSE': 'EGG'}
_PX_SHOP = {
    'BAKERY': ('EGG', 'WHEAT'), 'PIZZA_SHOP': ('MILK', 'TOMATO', 'WHEAT'),
    'BRUNCH_SPOT': ('EGG', 'WHEAT', 'STRAWBERRY'), 'YARN_STORE': ('WOOL',),
    'ICE_CREAM_SHOP': ('STRAWBERRY', 'MILK', 'WHEAT'), 'PET_CAFE': ('CARROT',),
    'SMOOTHIE_SHOP': ('STRAWBERRY', 'MILK'),
    'FARMERS_MARKET': ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY'),
}
_PX_PARAMS = {
    'CARROT': (35, 10000, 450, 'hinge', 1.00, 'sqrt', 0.70),
    'TOMATO': (60, 10000, 200, 'hinge', 0.40, 'sqrt', 0.60),
    'STRAWBERRY': (120, 10000, 100, 'sqrt', 0.70, 'linear', 1.60),
    'MELON': (250, 10000, 300, 'log', 0.20, 'sq', 3.60),
    'EGG': (50, 10000, 332, 'hinge', 0.40, 'log', 0.20),
    'MILK': (160, 10000, 122, 'sqrt', 0.60, 'linear', 1.60),
    'WOOL': (200, 10000, 105, 'log', 0.20, 'sq', 3.20),
}
_PX_STATES = {}
_PX_REPORT = {'px_turns': 0, 'px_holds': 0, 'px_held_units': 0, 'px_releases': 0,
              'px_room_releases': 0, 'px_floor_holds': 0, 'px_errors': 0,
              'fr_dmg': 0.0, 'fr_n': 0, 'dumper_step': -1}


def _px_shape(f, x, T):
    x = max(0.0, x)
    if f == 'linear':
        return x
    if f == 'sq':
        return x * x
    if f == 'sqrt':
        return _px_math.sqrt(x)
    if f == 'log':
        return _px_math.log(1.0 + x)
    if f == 'hinge':
        u = x / T
        return u + 8.0 * max(0.0, u - 1.0) ** 2
    return x


def _px_curve(item, params):
    base, I0, T, bf, bt, af, at = _PX_PARAMS[item]
    p = (params or {}).get(item) if isinstance(params, dict) else None
    if p:
        base, I0, T = p.get('base', base), p.get('I0', I0), p.get('T', T)
        bf, bt, af, at = p.get('below_func', bf), p.get('below_target', bt), p.get('above_func', af), p.get('above_target', at)
    return base, I0, T, bf, bt * base / _px_shape(bf, T, T), af, at * base / _px_shape(af, T, T)


def _px_price(curve, inv):
    base, I0, T, bf, bamp, af, aamp = curve
    if inv < I0:
        p = base + bamp * _px_shape(bf, I0 - inv, T)
    else:
        p = base - aamp * _px_shape(af, inv - I0, T)
    return max(1, int(round(p)))


def _px_lot(curve, level, q):
    """Revenue of q units sold into a book at `level`, and the book after."""
    rev = 0
    lv = level
    for _ in range(q):
        p = _px_price(curve, lv)
        rev += p
        if p > 1:
            lv += 1
    return rev, lv


def _px_draw(shops, step, item):
    n = 0
    if step % 4 == 0:
        for s in shops:
            items = _PX_SHOP.get(s, ())
            if item in items:
                n += 2 if len(items) == 1 else 1
    if step % 24 == 0:
        n += 1
    return n


def _px_unlock_rate(item):
    """Expected per-shop-tick drain one new random shop adds for `item`."""
    return sum((2 if len(v) == 1 else 1) for v in _PX_SHOP.values() if item in v) / float(len(_PX_SHOP))


def _px_state(seat, step):
    st = _PX_STATES.get(seat)
    if st is None or step <= st['step']:
        st = _PX_STATES[seat] = {'step': -1, 'prev': None, 'rtiles': {}, 'rstock': {}, 'backlog': {},
                                 'hours': {i: {} for i in _PX_WATCH + _PX_ITEMS},
                                 'sales': {i: [] for i in _PX_WATCH + _PX_ITEMS},
                                 'fr_dmg': 0.0, 'fr_n': 0, 'dumper': False}
    return st


def _px_rival_update(obs, st):
    prev = st['prev']
    step = int(obs['step'])
    seat = int(obs['player'])
    rival = obs['farms'][1 - seat]
    if prev and prev['step'] == step - 1:
        inv = obs['market']['inventory']
        turned = step % 24 == 0
        for item in set(_PX_WATCH + _PX_ITEMS):
            got = _px_gathered(st['rtiles'], rival, item, turned, prev['step'] // 24)
            if prev['prices'].get(item, 0) <= 1:
                st['rstock'][item] = 0      # sales at the floor are invisible; a racer dumps there
                continue
            sold = int(inv[item]) - prev['inv'][item] + _px_draw(prev['shops'], prev['step'], item) - prev['own'].get(item, 0)
            sold = max(0, sold)
            if sold:
                h = prev['step'] % 24
                st['hours'][item][h] = st['hours'][item].get(h, 0.0) + sold
                st['sales'][item].append((prev['step'], sold))
            st['rstock'][item] = max(0, st['rstock'].get(item, 0) + got - sold)
            # Front-run: the rival sold into a book while we sat on stock of the item.
            left = prev['left'].get(item, 0)
            if sold >= 2 and left >= 2 and item in _PX_WATCH and prev['step'] >= _PX_GATE_FROM:
                curve = _px_curve(item, obs['market'].get('params'))
                base = prev['inv'][item] + prev['own'].get(item, 0)
                dmg = left * max(0, _px_price(curve, base) - _px_price(curve, base + sold))
                st['fr_dmg'] += dmg
                st['fr_n'] += 1
                _PX_REPORT['fr_dmg'] += dmg
                _PX_REPORT['fr_n'] += 1
                if not st['dumper'] and st['fr_n'] >= _PX_GATE_N and prev['step'] < _PX_GATE_BY:
                    st['dumper'] = True
                    _PX_REPORT['dumper_step'] = step
    st['rtiles'] = _px_tiles(rival)


_PX_ANIMALS = {'GOOSE': (4, 1, 4), 'COW': (8, 2, 6), 'SHEEP': (6, 3, 6)}   # first_yield_day, interval, max_held
_PX_ONGOING = {'TOMATO': (8, 1, 4), 'STRAWBERRY': (10, 2, 4)}              # first_yield_day, interval, max_yield
_PX_COURIER = 0.3        # share of a gathered lot sold the same day (courier, hour >= 12)


def _px_tile_item(t):
    if not isinstance(t, dict):
        return None
    if t.get('kind') == 'PLANT':
        return t.get('crop')
    return _PX_ANIMAL_ITEM.get(t.get('animal'))


def _px_production(t, day, observed=False):
    """Units tile `t` adds at the end of `day` (engine _daily_refresh_*).

    Forecasts assume daily care (bonus = interval); `observed` uses the banked bonus
    plus that day's care, for reading a production that already happened.
    """
    a = t.get('animal')
    if a in _PX_ANIMALS:
        first, interval, cap = _PX_ANIMALS[a]
        since = day + 1 - int(t.get('placed_day', 0)) - first
        if since < 0 or since % interval:
            return 0
        bonus = min(interval, int(t.get('pending_care_bonus', 0) or 0) + 1) if observed else interval
        return 1 + bonus
    crop = t.get('crop')
    if t.get('kind') == 'PLANT' and crop in _PX_ONGOING:
        first, interval, cap = _PX_ONGOING[crop]
        since = day + 1 - int(t.get('planted_day', 0)) - first
        if since < 0 or since % interval or since // interval + 1 > cap:
            return 0
        return 2 if int(t.get('fertilized_until_day', -1)) >= day else 1
    return 0


def _px_gathered(prev_tiles, farm, item, day_turned, prev_day):
    """Units of `item` the farm harvested since the previous observation (public tiles)."""
    got = 0
    for (x, y), pt in prev_tiles.items():
        if _px_tile_item(pt) != item:
            continue
        y0 = int(pt.get('yield_units', 0) or 0)
        t = farm['tiles'][y][x]
        if _px_tile_item(t) != item:
            # a one-time crop harvested leaves an empty tile; decay ends in a weed
            if t is None and pt.get('kind') == 'PLANT':
                got += y0
            continue
        y1 = int(t.get('yield_units', 0) or 0)
        if day_turned:
            y1 -= _px_production(pt, prev_day, observed=True)
        if y1 < y0:
            got += y0 - max(0, y1)
    return got


def _px_tiles(farm):
    out = {}
    for y, row in enumerate(farm['tiles']):
        for x, t in enumerate(row):
            if _px_tile_item(t) in _PX_ITEMS:
                out[(x, y)] = dict(t)
    return out


def _px_rival_path(obs, st, item, H):
    """Expected rival units entering the book at each offset 0..H (market of step now+k).

    Built from what the rival holds and will produce, not from a rate: its hidden
    stock (gathered - sold) may sell at once; the yield standing on its tiles is
    gathered today and sold at the next day start (or same day by courier); each
    later end-of-day production is sold the following day the same way.
    """
    step = int(obs['step'])
    seat = int(obs['player'])
    rival = obs['farms'][1 - seat]
    path = [0.0] * (H + 1)

    def put(k, n):
        if 0 <= k <= H and n > 0:
            path[k] += n

    def lot(ready, n):
        # a lot standing from step `ready` on: courier share by hour 12, the rest at the next day start
        day_start = ((ready // 24) + 1) * 24
        noon = max(ready, (ready // 24) * 24 + 12)
        put(max(noon, step + 1) - step, _PX_COURIER * n)
        put(day_start - step, (1.0 - _PX_COURIER) * n)

    put(0, st['rstock'].get(item, 0))
    standing = 0
    for row in rival['tiles']:
        for t in row:
            if _px_tile_item(t) == item:
                standing += int(t.get('yield_units', 0) or 0)
    lot(step, standing)
    day = step // 24
    for d in range(day, day + H // 24 + 2):
        made = 0
        for row in rival['tiles']:
            for t in row:
                if _px_tile_item(t) == item:
                    made += _px_production(t, d)
        lot((d + 1) * 24, made)
    return path


def _px_drain_path(obs, item, H):
    step = int(obs['step'])
    shops = list(obs['town']['unlocked_shops'])
    unl = _px_unlock_rate(item)
    out = []
    extra = 0.0
    for k in range(H + 1):
        s = step + k
        if s % 24 == 0 and (s // 24) % 3 == 0 and s > 0 and len(shops) + extra < 8:
            extra += 1.0
        d = _px_draw(shops, s, item)
        if s % 4 == 0:
            d += extra * unl
        out.append(d)
    return out


def _px_plan(obs, st, item, stock):
    """Units of `item` to sell now (0..stock)."""
    step = int(obs['step'])
    curve = _px_curve(item, obs['market'].get('params'))
    I = int(obs['market']['inventory'][item])
    H = max(0, min(_PX_H, _PX_LAST - 1 - step))
    if H <= 0 or stock <= 0:
        return stock, 0.0
    rival = _px_rival_path(obs, st, item, H)
    drain = _px_drain_path(obs, item, H)
    # Book level just before our lot at offset k: rival sales at offsets < k plus
    # half of those at k (same-turn lockstep interleave), minus drains at offsets < k.
    levels = []
    cum_r = 0.0
    cum_d = 0.0
    for k in range(H + 1):
        levels.append(I - cum_d + cum_r + 0.5 * rival[k])
        cum_r += rival[k]
        cum_d += drain[k]
    # Never let the rival sell first: a held lot must sell before the rival's next
    # forecast lot, or our withheld supply only lifts the rival's price (sub 53 g2:
    # unrestricted holds +$202 own, -$776 margin).
    if _PX_BEFORE_RIVAL:
        first = next((k for k in range(H + 1) if rival[k] >= _PX_RIVAL_MIN), H + 1)
        cands = list(range(1, min(H, first - 1) + 1))
    else:
        cands = list(range(1, H + 1))
    if not cands:
        return stock, 0.0
    memo = {}

    def lot(level, q):
        key = (level, q)
        if key not in memo:
            memo[key] = _px_lot(curve, level, q)[0]
        return memo[key]

    best_q, best_v = stock, None
    grid = sorted(set([0, stock] + [stock * j // 8 for j in range(1, 8)]))
    for q in grid:
        v_now, lv_now = _px_lot(curve, levels[0], q)
        shift = lv_now - levels[0]
        rest = stock - q
        v_later = 0.0
        if rest > 0:
            v_later = max((1.0 - _PX_DECAY) ** k * lot(int(round(levels[k] + shift)), rest) for k in cands) if cands else 0.0
        v = v_now + v_later
        if best_v is None or v > best_v + 1e-9:
            best_q, best_v = q, v
    v_all = _px_lot(curve, levels[0], stock)[0]
    if best_q < stock and best_v <= v_all * (1.0 + _PX_MARGIN) + 1:
        best_q = stock
    # At the floor the book cannot get worse for us: waiting costs nothing.
    if _PX_FLOOR_HOLD and step < _PX_FLOOR_LAST and _px_price(curve, levels[0]) <= 1 and best_q == stock:
        best_q = 0
        _PX_REPORT['px_floor_holds'] += 1
    return best_q, (best_v or 0.0) - v_all


def _px_stock(obs, action):
    stock = projected_shed(action, FarmView(obs))
    return {k: max(0, int(v)) for k, v in stock.items()}


def _px_room(obs, stock):
    carried = 0
    for inv in obs['private'].get('inventories') or []:
        if isinstance(inv, dict):
            carried += sum(max(0, int(v)) for k, v in inv.items() if k != 'WHEAT')
    return sum(v for k, v in stock.items() if k != 'WHEAT') + carried


def _px_apply(obs, action, st):
    step = int(obs['step'])
    market = [list(o) for o in (action.get('market') or []) if o]
    stock = _px_stock(obs, action)
    if step < _PX_FROM:
        return action, stock
    dump = _PX_MODE == 'dump' or (_PX_MODE == 'gate' and st['dumper'])
    if _PX_MODE == 'probe' or (_PX_MODE == 'gate' and not dump):
        return action, stock
    _PX_REPORT['px_turns'] += 1
    # The layer only withholds: it may sell what the parent sells this turn plus
    # what it withheld before, never more. The parent's own reserve (the PREDICT
    # library holding a lot for the rival's mid-day sale) is better than a dump
    # at the day start (sub 53 h1: forcing whole-stock sales cost ~$600/game).
    want = {}
    for item in _PX_ITEMS:
        parent_q = sum(max(0, int(o[2])) for o in market if len(o) >= 3 and o[0] == 'SELL' and o[1] == item)
        want[item] = stock.get(item, 0) if dump else min(stock.get(item, 0), parent_q + st['backlog'].get(item, 0))
    plans = {}
    for item in _PX_ITEMS:
        have = want[item]
        if have <= 0:
            st['backlog'][item] = 0
            continue
        if step >= _PX_LAST:
            plans[item] = (have, 0.0)
        else:
            plans[item] = _px_plan(obs, st, item, have)
    # Shed guard: release the lots with the smallest forecast gain until the room fits.
    held = sum(want[i] - plans[i][0] for i in plans)
    if held > 0 and _px_room(obs, stock) > _PX_ROOM:
        for item in sorted(plans, key=lambda i: plans[i][1]):
            if _px_room(obs, stock) - sum(plans[i][0] for i in plans) <= _PX_ROOM:
                break
            if plans[item][0] < want[item]:
                plans[item] = (want[item], 0.0)
                _PX_REPORT['px_room_releases'] += 1
    for item, (q, gain) in plans.items():
        idx = [i for i, o in enumerate(market) if len(o) >= 3 and o[0] == 'SELL' and o[1] == item]
        st['backlog'][item] = want[item] - q
        if q < want[item]:
            _PX_REPORT['px_holds'] += 1
            _PX_REPORT['px_held_units'] += want[item] - q
        if idx:
            market[idx[0]][2] = q
            for i in reversed(idx[1:]):
                del market[i]
        elif q > 0:
            if len(market) < 10:
                market.insert(0, ['SELL', item, q])
                _PX_REPORT['px_releases'] += 1
    market = [o for o in market if not (len(o) >= 3 and o[0] == 'SELL' and int(o[2]) <= 0)]
    return dict(action, market=market), stock


_PX_PARENT = agent
del agent


def agent(observation, configuration=None):
    step = int(observation['step'])
    seat = int(observation['player'])
    st = _px_state(seat, step)
    if step == 0:
        for k in _PX_REPORT:
            _PX_REPORT[k] = 0
        _PX_REPORT['dumper_step'] = -1
    st['step'] = step
    try:
        _px_rival_update(observation, st)
    except Exception:
        _PX_REPORT['px_errors'] += 1
    action = _PX_PARENT(observation, configuration)
    try:
        action, stock = _px_apply(observation, action, st)
    except Exception:
        _PX_REPORT['px_errors'] += 1
        stock = None
    try:
        if stock is None:
            stock = _px_stock(observation, action)
        own = {}
        for o in action.get('market') or []:
            if o and o[0] == 'SELL' and len(o) >= 3 and o[1] in _PX_WATCH + _PX_ITEMS:
                n = min(max(0, int(o[2])), max(0, stock.get(o[1], 0) - own.get(o[1], 0)))
                own[o[1]] = own.get(o[1], 0) + n
        # Own sales at or below $1 never enter the book; count only what the curve lets in.
        own_in = {}
        for item, n in own.items():
            curve = _px_curve(item, observation['market'].get('params'))
            own_in[item] = _px_lot(curve, int(observation['market']['inventory'][item]), n)[1] - int(observation['market']['inventory'][item])
        items = set(_PX_WATCH + _PX_ITEMS)
        st['prev'] = {'step': step, 'inv': {i: int(observation['market']['inventory'][i]) for i in items},
                      'prices': {i: int(observation['market']['prices'][i]) for i in items},
                      'own': own_in, 'shops': list(observation['town']['unlocked_shops']),
                      'left': {i: max(0, stock.get(i, 0) - own.get(i, 0)) for i in items}}
    except Exception:
        _PX_REPORT['px_errors'] += 1
        st['prev'] = None
    return action


agent.telemetry = _PX_REPORT
