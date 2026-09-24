"""Submission 31 layer: Merging our methods with the 2,945 v9/4 chassis.

Includes:
1. Wheat Pump (steps 360-710, step % 4 == 0) with rival-pumper detection and seat-priority ordering.
2. Robust Animal Placement & Weeds Repair (preventing lost animals to weeds or unbuilt coops/pastures).
3. Market Optimization: Pruning redundant 0-stock sales and merging duplicate sales to respect the 10-order cap.
4. Accelerated Perishable Shed Deposits for idle workers on shed-access tiles.
5. Final Seed Feasibility Guard (converting excess plantings to PASS when seeds run out).
"""
import copy


# ===========================================================================
# SUBMISSION 39: Profit-Aware Market Microstructure Controller (MPC)
# 1. Mandatory Pump Unwind with lowest-value eviction & physical reconciliation
# 2. Discrete Profit-Optimized Volume Sizing via unit lockstep price simulation
# 3. Probabilistic, decaying opponent flow tracking (phase-conditioned EMA)
# 4. Dense semantic market compiler replacing priority-inverting queue shifts
# 5. Dynamic state-dependent cash and shed reserve protection
# 6. Multi-worker sequential seed feasibility simulation
# ===========================================================================

import math
import copy

_SUB39_PARENT = agent
del agent

_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 144, 710, 90
_PUMP_ROOM = 10
_PUMP_CONSUMERS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP')
_SUB39_ACCESS = ((4, 4), (5, 4), (4, 5), (5, 5))
_EQ_ITEMS = frozenset(("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"))

_MPC_STATES = {}
_SUB39_REPORT = {
    'pump_buys': 0, 'pump_units': 0, 'pump_skips': 0,
    'unwind_sells': 0, 'unwind_units': 0, 'unwind_evictions': 0,
    'animal_repairs': 0, 'perishable_deposits': 0,
    'merged_sales': 0, 'seed_shortfalls': 0, 'mpc_errors': 0
}


def _get_cash_reserve(step):
    """Dynamic cash reserve: higher early to protect land/hires, lower late."""
    if step < 260:
        return 500
    elif step < 600:
        return 350
    else:
        return 150


def _get_shed_reserve(step):
    """Dynamic shed reserve: protect slots during peak harvest windows."""
    if (240 <= step <= 270) or (480 <= step <= 510):
        return 30
    return _PUMP_ROOM


def _mpc_state(obs):
    seat = int(obs['player'])
    step = int(obs['step'])
    st = _MPC_STATES.get(seat)
    if st is None or step <= st.get('last_step', -1):
        st = _MPC_STATES[seat] = {
            'last_step': -1,
            'prev_inv': 10000,
            'prev_buy': 0,
            'prev_sell': 0,
            'rival_buy_hat': 0.0,
            'rival_sell_hat': 0.0,
            'confidence': 0.0,
            'held': 0,
            'bought_step': -1,
            'pending_unwind': 0,
            'unwind_step': -1,
            'shed_before': 0,
            'repairs': {},
        }
    return st


def _mpc_town_demand(obs, step):
    count = sum(shop in _PUMP_CONSUMERS for shop in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return count + (1 if step % 24 == 0 else 0)


def _mpc_flow_update(obs, st):
    step = int(obs['step'])
    inv = int(obs['market']['inventory']['WHEAT'])
    if st['last_step'] == step - 1:
        d_prev = _mpc_town_demand(obs, step - 1)
        x_t = inv - st['prev_inv'] + st['prev_buy'] - st['prev_sell'] + d_prev

        if step % 4 == 1:
            rival_buy = max(0, -x_t)
            st['rival_buy_hat'] = 0.65 * st['rival_buy_hat'] + 0.35 * rival_buy
            if rival_buy >= 20:
                st['confidence'] = min(1.0, st['confidence'] + 0.5)
        elif step % 4 == 2:
            rival_sell = max(0, x_t)
            st['rival_sell_hat'] = 0.65 * st['rival_sell_hat'] + 0.35 * rival_sell
            if rival_sell >= 20:
                st['confidence'] = min(1.0, st['confidence'] + 0.5)

        if step % 4 == 0:
            st['confidence'] *= 0.85

    st['last_step'] = step
    st['prev_inv'] = inv
    st['prev_buy'] = 0
    st['prev_sell'] = 0


def _wheat_price(curr_inv, params):
    I0 = 10000
    if curr_inv < I0:
        return max(1, int(round(25.0 + math.sqrt(I0 - curr_inv))))
    else:
        diff = curr_inv - I0
        val = 25.0 - 0.2 * 25.0 * (math.log(1.0 + diff) / math.log(401.0))
        return max(1, int(round(val)))


def _simulate_lockstep_round_trip(inv_start, q, q_opp_buy, q_opp_sell, d_town, seat, params):
    """Simulates exact per-unit lockstep turn execution."""
    curr_inv = inv_start
    cost = 0
    n_buy = max(q, q_opp_buy)
    for i in range(n_buy):
        if seat == 0 and i < q:
            curr_inv -= 1
            cost += _wheat_price(curr_inv, params)
        if seat == 1 and i < q_opp_buy:
            curr_inv -= 1
        if seat == 1 and i < q:
            curr_inv -= 1
            cost += _wheat_price(curr_inv, params)
        if seat == 0 and i < q_opp_buy:
            curr_inv -= 1

    curr_inv -= d_town

    rev = 0
    n_sell = max(q, q_opp_sell)
    for i in range(n_sell):
        if seat == 0 and i < q:
            p = _wheat_price(curr_inv, params)
            rev += p
            if p > 1:
                curr_inv += 1
        if seat == 1 and i < q_opp_sell:
            p = _wheat_price(curr_inv, params)
            if p > 1:
                curr_inv += 1
        if seat == 1 and i < q:
            p = _wheat_price(curr_inv, params)
            rev += p
            if p > 1:
                curr_inv += 1
        if seat == 0 and i < q_opp_sell:
            p = _wheat_price(curr_inv, params)
            if p > 1:
                curr_inv += 1

    return rev - cost


def _optimize_wheat_volume(obs, st, seat, step, room, cash_limit):
    if step < _PUMP_FROM or step > _PUMP_TO or step % 4 != 0 or step % 24 == 0:
        return 0
    num_wheat_shops = sum(s in _PUMP_CONSUMERS for s in obs['town']['unlocked_shops'])
    if num_wheat_shops == 0:
        return 0

    conf = st['confidence']
    if conf >= 0.4 and seat == 1:
        _SUB39_REPORT['pump_skips'] += 1
        return 0

    d_town = _mpc_town_demand(obs, step)
    inv_start = int(obs['market']['inventory']['WHEAT'])
    params = obs['market'].get('params')

    q_max = min(_PUMP_MAX, room, cash_limit)
    if q_max < 5:
        return 0

    candidates = {0, q_max}
    for q in range(10, q_max + 1, 10):
        candidates.add(q)
    for q in (25, 40, 60, 80, 90):
        if q <= q_max:
            candidates.add(q)

    q_opp_buy = int(round(st['rival_buy_hat'])) if conf > 0.2 else 0
    q_opp_sell = int(round(st['rival_sell_hat'])) if conf > 0.2 else 0
    if q_opp_buy <= 0 and conf >= 0.4:
        q_opp_buy = 40
        q_opp_sell = 40

    best_q = 0
    best_score = 0.0

    for q in sorted(candidates):
        if q == 0:
            continue
        pi_passive = _simulate_lockstep_round_trip(inv_start, q, 0, 0, d_town, seat, params)
        pi_active = _simulate_lockstep_round_trip(inv_start, q, q_opp_buy, q_opp_sell, d_town, seat, params)

        expected_pi = conf * pi_active + (1.0 - conf) * pi_passive
        downside = min(0.0, pi_active, pi_passive)
        score = expected_pi + 2.0 * downside

        if score > best_score and expected_pi >= 1.0:
            best_score = score
            best_q = q

    if best_q == 0 and conf < 0.2:
        heuristic_q = min(q_max, max(25, num_wheat_shops * 40))
        if heuristic_q > 0:
            best_q = heuristic_q

    return best_q


def _force_unwind(market, order, prices, at_front=False):
    """Guaranteed injection of mandatory unwind order by evicting lowest-value optional order."""
    if len(market) < 10:
        if at_front:
            market.insert(0, order)
        else:
            market.append(order)
        return market

    min_idx = -1
    min_val = float('inf')
    for idx in range(len(market)):
        o = market[idx]
        if not o or len(o) < 2:
            min_idx = idx
            break
        if o[0] in ('BUY_LAND', 'HIRE', 'BUY_ANIMAL'):
            continue
        if o[0] == 'SELL':
            val = float(int(o[2])) * prices.get(o[1], 1) if len(o) >= 3 else 0.0
        else:
            val = 50.0
        if val < min_val:
            min_val = val
            min_idx = idx

    if min_idx != -1:
        market.pop(min_idx)
        _SUB39_REPORT['unwind_evictions'] += 1
        if at_front:
            market.insert(0, order)
        else:
            market.append(order)
    return market


def _dense_semantic_compiler(market, projected_stock, step):
    """Dense semantic compiler preserving priority without empty holes."""
    stock = dict(projected_stock)
    revised = []

    for raw in market:
        if not raw:
            continue
        order = list(raw) if isinstance(raw, (list, tuple)) else raw
        if isinstance(order, list) and len(order) >= 3 and order[0] == "SELL":
            item = order[1]
            req = max(0, int(order[2]))
            if req >= 900 or step >= 710 or item not in _EQ_ITEMS:
                revised.append(order)
                continue
            avail = max(0, int(stock.get(item, 0)))
            qty = min(req, avail)
            stock[item] = avail - qty
            if qty > 0:
                order[2] = qty
                revised.append(order)
        else:
            revised.append(order)

    merged = []
    for order in revised:
        if merged and order and merged[-1] and order[0] == 'SELL' and merged[-1][0] == 'SELL' and len(order) >= 3 and len(merged[-1]) >= 3 and order[1] == merged[-1][1]:
            merged[-1][2] = int(merged[-1][2]) + int(order[2])
            _SUB39_REPORT['merged_sales'] += 1
        else:
            merged.append(order)

    return merged[:10]


def _sub39_controller(obs, action, st):
    result = dict(action)
    step = int(obs['step'])
    day = step // 24
    seat = int(obs['player'])
    farm = obs['farms'][seat]
    private = obs['private']
    shed = private.get('shed', {}) or {}
    prices = obs['market']['prices']

    # 1. Update opponent flow tracking
    _mpc_flow_update(obs, st)

    # 2. Field worker repairs & accelerated perishable offloading
    positions = [farm['farmer'], *farm['hands']]
    workers = [list(result.get('farmer') or ['PASS']), *[list(h) for h in result.get('hands') or []]]
    workers += [['PASS']] * (len(positions) - len(workers))

    accelerated = {}
    for actor in range(min(len(workers), len(positions))):
        pos = tuple(positions[actor])
        command = workers[actor]
        tile = farm['tiles'][pos[1]][pos[0]]
        inv = private['inventories'][actor] if actor < len(private['inventories']) else {}

        # Animal placement repair
        pending = st['repairs'].get(actor)
        if pending and (pending[0] != pos or pending[2] != day):
            del st['repairs'][actor]
            pending = None

        has_animal = isinstance(tile, dict) and bool(tile.get('animal'))
        target_animal = None
        if len(command) >= 2 and command[0] == 'PLACE' and command[1] in ('GOOSE', 'COW', 'SHEEP') and inv.get(command[1], 0) > 0:
            target_animal = command[1]

        if target_animal and not has_animal and tile != 'LOCKED':
            wanted = 'COOP' if target_animal == 'GOOSE' else 'PASTURE'
            if not isinstance(tile, dict) or tile.get('kind') != wanted:
                st['repairs'][actor] = (pos, target_animal, day)
                workers[actor] = ['BUILD_' + wanted] if tile is None else ['DIG']
                _SUB39_REPORT['animal_repairs'] += 1
            elif not has_animal:
                workers[actor] = ['PLACE', target_animal]
                if actor in st['repairs']:
                    del st['repairs'][actor]
        elif pending and inv.get(pending[1], 0) > 0 and _is_noop(command, tile, inv, private['seeds'], pos, 10):
            wanted = 'COOP' if pending[1] == 'GOOSE' else 'PASTURE'
            if isinstance(tile, dict) and tile.get('kind') == wanted and not has_animal:
                workers[actor] = ['PLACE', pending[1]]
                del st['repairs'][actor]
            elif tile is None:
                workers[actor] = ['BUILD_' + wanted]

        # Accelerated deposits on idle pass/noop near shed
        if pos in _SUB39_ACCESS and _is_noop(command, tile, inv, private['seeds'], pos, 10):
            for item in sorted(('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG', 'CARROT', 'TOMATO'),
                               key=lambda k: -inv.get(k, 0) * prices.get(k, 0)):
                qty = inv.get(item, 0)
                if qty > 0:
                    workers[actor] = ['PLACE', item, qty]
                    accelerated[item] = accelerated.get(item, 0) + qty
                    _SUB39_REPORT['perishable_deposits'] += 1
                    break

    # 3. Sequential Seed Feasibility Guard
    remaining_seeds = dict(private['seeds'])
    for actor, cmd in enumerate(workers):
        if cmd and cmd[0] == 'PLANT' and len(cmd) > 1:
            crop = cmd[1]
            if remaining_seeds.get(crop, 0) > 0:
                remaining_seeds[crop] -= 1
            else:
                workers[actor] = ['PASS']
                _SUB39_REPORT['seed_shortfalls'] += 1

    result['farmer'], result['hands'] = workers[0], workers[1:]
    market = [list(o) for o in (result.get('market') or [])]

    # 4. Sell newly deposited goods immediately
    if accelerated:
        stock = projected_shed(result, FarmView(obs))
        for item, qty in accelerated.items():
            if int(prices.get(item, 0)) >= 2:
                planned = sum(max(0, int(o[2])) for o in market if len(o) >= 3 and o[:2] == ['SELL', item])
                avail = max(0, int(stock.get(item, 0)) - planned)
                if avail > 0:
                    merged = False
                    for o in market:
                        if len(o) >= 3 and o[:2] == ['SELL', item] and int(o[2]) > 0:
                            o[2] = int(o[2]) + avail
                            merged = True
                            break
                    if not merged and len(market) < 10:
                        market.append(['SELL', item, avail])

    # 5. Mandatory Pump Unwind State Machine
    current_wheat = int(shed.get('WHEAT', 0))
    if st['pending_unwind'] > 0:
        if current_wheat < st['shed_before']:
            sold = st['shed_before'] - current_wheat
            st['held'] = max(0, st['held'] - sold)
            st['pending_unwind'] = 0
            st['bought_step'] = -1
        elif step >= st['unwind_step'] + 2:
            st['bought_step'] = step - 1

    if st['bought_step'] == step - 1 and st['held'] > 0:
        held_actual = min(st['held'], current_wheat)
        if held_actual > 0:
            merged = False
            for o in market:
                if len(o) >= 3 and o[0] == 'SELL' and o[1] == 'WHEAT' and 0 < int(o[2]) < 900:
                    o[2] = int(o[2]) + held_actual
                    merged = True
                    break
            if not merged:
                at_front = (st['confidence'] >= 0.3 and seat == 0)
                market = _force_unwind(market, ['SELL', 'WHEAT', held_actual], prices, at_front=at_front)
            st['pending_unwind'] = held_actual
            st['shed_before'] = current_wheat
            st['unwind_step'] = step
            st['bought_step'] = -1
            _SUB39_REPORT['unwind_sells'] += 1
            _SUB39_REPORT['unwind_units'] += held_actual

    # 6. Profit-Optimized Wheat Pump Entry
    can_pump = (step >= _PUMP_FROM and step <= _PUMP_TO and step % 4 == 0 and step % 24 != 0)
    has_wheat_order = any(len(o) >= 3 and o[1] == 'WHEAT' and o[0] in ('SELL', 'BUY_PRODUCT') for o in market)
    if can_pump and len(market) < 10 and not has_wheat_order and st['bought_step'] == -1 and st['pending_unwind'] == 0:
        stock_proj = projected_shed(result, FarmView(obs))
        shed_reserve = _get_shed_reserve(step)
        cash_reserve = _get_cash_reserve(step)

        room = max(0, 100 - sum(stock_proj.values()) - shed_reserve)
        price_wheat_est = int(prices.get('WHEAT', 25)) + 3
        cash_limit = max(0, int((float(farm['money']) - cash_reserve) / max(1, price_wheat_est)))

        q_star = _optimize_wheat_volume(obs, st, seat, step, room, cash_limit)
        if q_star > 0:
            if st['confidence'] >= 0.3 and seat == 0:
                market.insert(0, ['BUY_PRODUCT', 'WHEAT', q_star])
            else:
                market.append(['BUY_PRODUCT', 'WHEAT', q_star])
            st['held'] = q_star
            st['bought_step'] = step
            st['shed_before'] = current_wheat
            _SUB39_REPORT['pump_buys'] += 1
            _SUB39_REPORT['pump_units'] += q_star
        else:
            _SUB39_REPORT['pump_skips'] += 1

    # 7. Dense Semantic Market Compaction
    stock_proj = projected_shed(result, FarmView(obs))
    result['market'] = _dense_semantic_compiler(market, stock_proj, step)

    # 8. Track wheat commitments for rival flow filter
    st['prev_buy'] = sum(int(o[2]) for o in result['market'] if len(o) >= 3 and o[:2] == ['BUY_PRODUCT', 'WHEAT'])
    st['prev_sell'] = sum(int(o[2]) for o in result['market'] if len(o) >= 3 and o[:2] == ['SELL', 'WHEAT'])

    return result


def agent(observation, configuration=None):
    st = _mpc_state(observation)
    result = _SUB39_PARENT(observation, configuration)
    try:
        return _sub39_controller(observation, result, st)
    except Exception:
        _SUB39_REPORT['mpc_errors'] += 1
        return result


agent.telemetry = _SUB39_REPORT
