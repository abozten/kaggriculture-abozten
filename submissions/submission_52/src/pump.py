"""Wheat pump market layer (sub 39's MPC pump, as sub 58 runs it), wrapped around farm.py's action.

On turns just before a town drain (step % 4 == 0, not hour 0) buy q wheat, sell it back the next turn
after the wheat shops have drained the book; q maximises the simulated lockstep round trip, with the
rival's pump flow tracked from the book. farm.py sells its own wheat surplus every hour, which would
block entry: on an entry turn that sale is deferred to the unwind (which sells at least the pumped units).

sub 58 vs sub 52 (8 CRN games, days 11-27): wheat bought $218k / sold $228k vs our $5k / $8k.
"""
import math

PUMP_FROM, PUMP_TO, PUMP_MAX = 144, 710, 90
PUMP_ROOM = 10
CONSUMERS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP')
SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
_STATES = {}
REPORT = {'buys': 0, 'units': 0, 'skips': 0, 'unwinds': 0}


def cash_reserve(step):
    return 500 if step < 260 else 350 if step < 600 else 150


def shed_reserve(step):
    return 30 if (240 <= step <= 270) or (480 <= step <= 510) else PUMP_ROOM


def state(obs):
    seat, step = int(obs['player']), int(obs['step'])
    st = _STATES.get(seat)
    if st is None or step <= st['last_step']:
        st = _STATES[seat] = dict(last_step=-1, prev_inv=10000, prev_buy=0, prev_sell=0, rival_buy_hat=0.0,
                                  rival_sell_hat=0.0, confidence=0.0, held=0, bought_step=-1, pending_unwind=0,
                                  unwind_step=-1, shed_before=0)
    return st


def town_demand(obs, step):
    n = sum(s in CONSUMERS for s in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return n + (1 if step % 24 == 0 else 0)


def flow_update(obs, st):
    step = int(obs['step'])
    inv = int(obs['market']['inventory']['WHEAT'])
    if st['last_step'] == step - 1:
        x = inv - st['prev_inv'] + st['prev_buy'] - st['prev_sell'] + town_demand(obs, step - 1)
        if step % 4 == 1:
            rb = max(0, -x)
            st['rival_buy_hat'] = 0.65 * st['rival_buy_hat'] + 0.35 * rb
            if rb >= 20:
                st['confidence'] = min(1.0, st['confidence'] + 0.5)
        elif step % 4 == 2:
            rs = max(0, x)
            st['rival_sell_hat'] = 0.65 * st['rival_sell_hat'] + 0.35 * rs
            if rs >= 20:
                st['confidence'] = min(1.0, st['confidence'] + 0.5)
        if step % 4 == 0:
            st['confidence'] *= 0.85
    st['last_step'] = step
    st['prev_inv'] = inv
    st['prev_buy'] = st['prev_sell'] = 0


def wheat_price(inv):
    if inv < 10000:
        return max(1, int(round(25.0 + math.sqrt(10000 - inv))))
    return max(1, int(round(25.0 - 0.2 * 25.0 * (math.log(1.0 + inv - 10000) / math.log(401.0)))))


def round_trip(inv, q, ob, os_, d_town, seat):
    """Exact per-unit lockstep: buys interleave with the rival's this turn, sells next turn after the drain."""
    cost = 0
    for i in range(max(q, ob)):
        for who in ((0, 1) if seat == 0 else (1, 0)):
            if who == 0 and i < q:
                inv -= 1
                cost += wheat_price(inv)
            elif who == 1 and i < ob:
                inv -= 1
    inv -= d_town
    rev = 0
    for i in range(max(q, os_)):
        for who in ((0, 1) if seat == 0 else (1, 0)):
            if who == 0 and i < q:
                p = wheat_price(inv)
                rev += p
                inv += p > 1
            elif who == 1 and i < os_:
                inv += wheat_price(inv) > 1
    return rev - cost


def volume(obs, st, seat, step, room, cash_limit):
    shops = sum(s in CONSUMERS for s in obs['town']['unlocked_shops'])
    if not shops:
        return 0
    conf = st['confidence']
    if conf >= 0.4 and seat == 1:
        return 0
    q_max = min(PUMP_MAX, room, cash_limit)
    if q_max < 5:
        return 0
    d_town = town_demand(obs, step)
    inv = int(obs['market']['inventory']['WHEAT'])
    cands = {q_max} | set(range(10, q_max + 1, 10)) | {q for q in (25, 40, 60, 80, 90) if q <= q_max}
    ob = int(round(st['rival_buy_hat'])) if conf > 0.2 else 0
    os_ = int(round(st['rival_sell_hat'])) if conf > 0.2 else 0
    if ob <= 0 and conf >= 0.4:
        ob = os_ = 40
    best_q, best = 0, 0.0
    for q in sorted(cands):
        pp = round_trip(inv, q, 0, 0, d_town, seat)
        pa = round_trip(inv, q, ob, os_, d_town, seat)
        exp = conf * pa + (1 - conf) * pp
        score = exp + 2.0 * min(0.0, pa, pp)
        if score > best and exp >= 1.0:
            best, best_q = score, q
    if best_q == 0 and conf < 0.2:
        best_q = min(q_max, max(25, shops * 40))
    return best_q


def projected_shed(obs, action):
    """Shed after this turn's unit actions (drops and placements land before the market runs)."""
    pv = obs['private']
    shed = dict(pv.get('shed', {}))
    farm = obs['farms'][obs['player']]
    pos = [tuple(farm['farmer'])] + [tuple(p) for p in farm.get('hands') or []]
    acts = [action.get('farmer')] + list(action.get('hands') or [])
    invs = pv.get('inventories', [])
    for u, a in enumerate(acts):
        if not a or u >= len(pos) or pos[u] not in SHED:
            continue
        inv = invs[u] if u < len(invs) else {}
        if a[0] == 'DROP':
            for k, n in inv.items():
                if k in PRODUCTS:
                    shed[k] = shed.get(k, 0) + n
        elif a[0] == 'PLACE' and len(a) > 2 and a[1] in PRODUCTS:
            shed[a[1]] = shed.get(a[1], 0) + int(a[2])
    return shed


def evict_insert(market, order, prices, front):
    if len(market) >= 10:
        cand = [(float(o[2]) * prices.get(o[1], 1) if o[0] == 'SELL' and len(o) > 2 else 50.0, i)
                for i, o in enumerate(market) if o and o[0] not in ('BUY_LAND', 'HIRE', 'BUY_ANIMAL')]
        if not cand:
            return market
        market.pop(min(cand)[1])
    if front:
        market.insert(0, order)
    else:
        market.append(order)
    return market


def layer(obs, action):
    st = state(obs)
    flow_update(obs, st)
    step, seat = int(obs['step']), int(obs['player'])
    farm = obs['farms'][seat]
    prices = obs['market']['prices']
    shed = obs['private'].get('shed', {}) or {}
    market = [list(o) for o in (action.get('market') or [])]
    wheat = int(shed.get('WHEAT', 0))
    # unwind: last turn's pumped wheat is sold now
    if st['pending_unwind'] > 0:
        if wheat < st['shed_before']:
            st['held'] = max(0, st['held'] - (st['shed_before'] - wheat))
            st['pending_unwind'] = 0
            st['bought_step'] = -1
        elif step >= st['unwind_step'] + 2:
            st['bought_step'] = step - 1
    if st['bought_step'] == step - 1 and st['held'] > 0:
        held = min(st['held'], wheat)
        if held > 0:
            own = [o for o in market if o[0] == 'SELL' and o[1] == 'WHEAT']
            if own:
                own[0][2] = max(int(own[0][2]), held)
            else:
                market = evict_insert(market, ['SELL', 'WHEAT', held], prices, st['confidence'] >= 0.3 and seat == 0)
            st.update(pending_unwind=held, shed_before=wheat, unwind_step=step, bought_step=-1)
            REPORT['unwinds'] += 1
    # entry
    if (PUMP_FROM <= step <= PUMP_TO and step % 4 == 0 and step % 24 != 0 and st['bought_step'] == -1
            and st['pending_unwind'] == 0 and not any(o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT' for o in market)):
        deferred = [o for o in market if o[0] == 'SELL' and o[1] == 'WHEAT']
        rest = [o for o in market if not (o[0] == 'SELL' and o[1] == 'WHEAT')]
        if len(rest) < 10:
            stock = projected_shed(obs, action)
            room = max(0, 100 - sum(stock.values()) - shed_reserve(step))
            cash_limit = max(0, int((float(farm['money']) - cash_reserve(step)) / max(1, int(prices.get('WHEAT', 25)) + 3)))
            q = volume(obs, st, seat, step, room, cash_limit)
            if q > 0:
                market = rest
                if st['confidence'] >= 0.3 and seat == 0:
                    market.insert(0, ['BUY_PRODUCT', 'WHEAT', q])
                else:
                    market.append(['BUY_PRODUCT', 'WHEAT', q])
                st.update(held=q, bought_step=step, shed_before=wheat)
                REPORT['buys'] += 1
                REPORT['units'] += q
            else:
                REPORT['skips'] += 1
            del deferred
    market = market[:10]
    st['prev_buy'] = sum(int(o[2]) for o in market if o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT')
    st['prev_sell'] = sum(int(o[2]) for o in market if o[0] == 'SELL' and o[1] == 'WHEAT')
    out = dict(action)
    out['market'] = market
    return out
