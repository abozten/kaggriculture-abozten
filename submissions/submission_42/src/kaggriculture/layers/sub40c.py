"""Current Sub40C MPC layer.

This module intentionally imports the frozen Submission-39 runtime wholesale.
That preserves the historical wrapper chain while keeping current work isolated
from the large legacy source.
"""

# DEV_BASE_BRIDGE_BEGIN
from ..legacy import sub39_runtime as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB39_PARENT = agent
del agent

# Re-raise masked layer errors during development. Keep False in the
# competition build so a bad turn reverts to the parent action instead of
# crashing the episode.
DEBUG = False

# LITE_MODE (Sub42 v4): market-only shadow controller. Worker sections
# (repairs, accelerated deposits, seed guard) are skipped so farmer/hands are
# byte-identical to the parent action; only the market queue is compiled.
# Probe-proven: worker grafts perturb inventory-conditioned routing (escapes).
LITE_MODE = True

_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 144, 710, 40
_PUMP_ROOM = 10
_PUMP_CONSUMERS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP')
_SUB39_ACCESS = ((4, 4), (5, 4), (4, 5), (5, 5))
_EQ_ITEMS = frozenset(("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"))
_BASE_PRICES = {k: v['base'] for k, v in _R37_MARKET_PARAMS.items()}

_MPC_STATES = {}
_SUB40C_REPORT = {
    'pump_buys': 0, 'pump_units': 0, 'pump_skips': 0,
    'unwind_sells': 0, 'unwind_units': 0, 'unwind_evictions': 0,
    'animal_repairs': 0, 'perishable_deposits': 0,
    'merged_sales': 0, 'seed_shortfalls': 0, 'mpc_errors': 0,
    'must_execute_count': 0, 'must_execute_overflow': 0,
    'critical_admitted': 0, 'critical_deferred': 0,
    'optional_admitted': 0, 'optional_deferred': 0,
    'q_star_optimizations': 0, 'dependency_dag_edges': 0,
    'infeasible_buys_pruned': 0,
}

_EXACT_MARKET_PARAMS = {
    'CARROT': {'I0': 10000, 'T': 450, 'above_func': 'sqrt', 'above_target': 0.7, 'base': 35, 'below_func': 'hinge', 'below_target': 1.0},
    'EGG': {'I0': 10000, 'T': 332, 'above_func': 'log', 'above_target': 0.2, 'base': 50, 'below_func': 'hinge', 'below_target': 0.4},
    'FERTILIZER': {'I0': 10000, 'T': 200, 'above_func': 'linear', 'above_target': 0.4, 'base': 100, 'below_func': 'linear', 'below_target': 0.4},
    'MELON': {'I0': 10000, 'T': 300, 'above_func': 'sq', 'above_target': 3.6, 'base': 250, 'below_func': 'log', 'below_target': 0.2},
    'MILK': {'I0': 10000, 'T': 122, 'above_func': 'linear', 'above_target': 1.6, 'base': 160, 'below_func': 'sqrt', 'below_target': 0.6},
    'STRAWBERRY': {'I0': 10000, 'T': 100, 'above_func': 'linear', 'above_target': 1.6, 'base': 120, 'below_func': 'sqrt', 'below_target': 0.7},
    'TOMATO': {'I0': 10000, 'T': 200, 'above_func': 'sqrt', 'above_target': 0.6, 'base': 60, 'below_func': 'hinge', 'below_target': 0.4},
    'WHEAT': {'I0': 10000, 'T': 400, 'above_func': 'log', 'above_target': 0.2, 'base': 25, 'below_func': 'sqrt', 'below_target': 0.8},
    'WOOL': {'I0': 10000, 'T': 105, 'above_func': 'sq', 'above_target': 3.2, 'base': 200, 'below_func': 'log', 'below_target': 0.2},
}

_EXACT_SHOPS = {
    'BAKERY': ('EGG', 'WHEAT'),
    'PIZZA_SHOP': ('MILK', 'TOMATO', 'WHEAT'),
    'BRUNCH_SPOT': ('EGG', 'WHEAT', 'STRAWBERRY'),
    'YARN_STORE': ('WOOL',),
    'ICE_CREAM_SHOP': ('STRAWBERRY', 'MILK', 'WHEAT'),
    'PET_CAFE': ('CARROT',),
    'SMOOTHIE_SHOP': ('STRAWBERRY', 'MILK'),
    'FARMERS_MARKET': ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY'),
}

_EXACT_TOWN_CENTER_PRODUCTS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL')
_ALL_PRODUCTS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER')

PRIORITY_SURVIVAL = 1000
PRIORITY_CONFIRMED_PUMP_UNWIND = 900
PRIORITY_LIQUIDITY = 800
PRIORITY_CAPACITY = 700
PRIORITY_ROUTE_BUY = 400
PRIORITY_PROFIT_SELL = 300
PRIORITY_PUMP_ENTRY = 200
PRIORITY_OPTIONAL_BUY = 100


def _exact_shape(func, x, T=None):
    x = max(0.0, float(x))
    if func == "linear": return x
    if func == "sq":     return x * x
    if func == "sqrt":   return math.sqrt(x)
    if func == "log":    return math.log(1.0 + x)
    if func == "log10":  return math.log10(1.0 + x)
    if func == "hinge":
        if not T or T <= 0:
            return x
        u = x / T
        return u + 8.0 * max(0.0, u - 1.0) ** 2
    return x


def _exact_market_price(item, inventory, params=None):
    p = (params or _EXACT_MARKET_PARAMS).get(item)
    if not p:
        return 1
    base = p["base"]
    I0 = p["I0"]
    T = p["T"]
    inv = float(inventory)
    if inv < I0:
        f = p["below_func"]
        amp = p["below_target"] * base / _exact_shape(f, T, T)
        price = base + amp * _exact_shape(f, I0 - inv, T)
    else:
        f = p["above_func"]
        amp = p["above_target"] * base / _exact_shape(f, T, T)
        price = base - amp * _exact_shape(f, inv - I0, T)
    return max(1, int(round(price)))


def _exact_sell_revenue(item, inventory, qty, params=None):
    inv = int(inventory)
    rev = 0
    for _ in range(qty):
        p = _exact_market_price(item, inv, params)
        rev += p
        if p > 1:
            inv += 1
    return rev, inv


def get_next_peak_step(step: int, strictly_future: bool = True) -> int:
    delta = (1 - step) % 4
    if strictly_future and delta == 0:
        delta = 4
    return step + delta


def get_step_town_drain(item, step, town_shops):
    drain = 0
    if step % 4 == 0:
        for shop in town_shops:
            prods = _EXACT_SHOPS.get(shop, ())
            if item in prods:
                mult = 2 if len(prods) == 1 else 1
                drain += mult
    if step % 24 == 0 and item in _EXACT_TOWN_CENTER_PRODUCTS:
        drain += 1
    return drain


def _get_cash_reserve(step):
    if step < 260:
        return 500
    elif step < 600:
        return 350
    else:
        return 150


def _get_shed_reserve(step):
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
            'prev_inv': {p: 10000 for p in _ALL_PRODUCTS},
            'prev_own_buys': {p: 0 for p in _ALL_PRODUCTS},
            'prev_own_sells': {p: 0 for p in _ALL_PRODUCTS},
            'rival_buy_hat': 0.0,
            'rival_sell_hat': 0.0,
            'flow_ema': {p: [0.0, 0.0, 0.0, 0.0] for p in _ALL_PRODUCTS},
            'flow_var': {p: [1.0, 1.0, 1.0, 1.0] for p in _ALL_PRODUCTS},
            'confidence': 0.0,
            'held': 0,
            'bought_step': -1,
            'requested_entry': 0,
            'entry_pre_market_wheat': 0,
            'entry_step': -1,
            'pending_unwind': 0,
            'unwind_step': -1,
            'shed_before': 0,
            'repairs': {},
            'deferred_sales': [],
        }
    return st


def _sub40c_flow_update(obs, st):
    step = int(obs['step'])
    town_shops = obs['town'].get('unlocked_shops', []) or []
    curr_market_inv = obs['market'].get('inventory', {}) or {}
    seat = int(obs['player'])

    if st['last_step'] == step - 1:
        prev_s = step - 1
        prev_phase = prev_s % 4
        for item in _ALL_PRODUCTS:
            inv_now = int(curr_market_inv.get(item, 10000))
            inv_prev = int(st['prev_inv'].get(item, 10000))
            own_buys = int(st['prev_own_buys'].get(item, 0))
            own_sells = int(st['prev_own_sells'].get(item, 0))
            d_town = get_step_town_drain(item, prev_s, town_shops)

            # Reconstruct net rival flow (signed: positive = rival net sells, negative = rival net buys)
            rival_flow = (inv_now - inv_prev) - own_sells + own_buys + d_town

            if item == 'WHEAT':
                if prev_phase == 0:  # Rival pump entry phase
                    rival_buy = max(0.0, -float(rival_flow))
                    st['rival_buy_hat'] = 0.65 * st['rival_buy_hat'] + 0.35 * rival_buy
                    if rival_buy >= 20.0:
                        st['confidence'] = min(1.0, st['confidence'] + 0.5)
                elif prev_phase == 1:  # Rival pump unwind phase
                    rival_sell = max(0.0, float(rival_flow))
                    st['rival_sell_hat'] = 0.65 * st['rival_sell_hat'] + 0.35 * rival_sell
                    if rival_sell >= 20.0:
                        st['confidence'] = min(1.0, st['confidence'] + 0.5)

            alpha = 0.25
            old_mu = st['flow_ema'][item][prev_phase]
            diff = float(rival_flow) - old_mu
            st['flow_ema'][item][prev_phase] = old_mu + alpha * diff
            old_var = st['flow_var'][item][prev_phase]
            st['flow_var'][item][prev_phase] = max(0.01, (1.0 - alpha) * old_var + alpha * (diff * diff))

        if step % 4 == 0:
            st['confidence'] *= 0.85

    st['last_step'] = step
    for item in _ALL_PRODUCTS:
        st['prev_inv'][item] = int(curr_market_inv.get(item, 10000))
        st['prev_own_buys'][item] = 0
        st['prev_own_sells'][item] = 0


def _evaluate_sell_now_vs_wait(item, qty, current_inv, step, town_shops, st):
    v_exec, _ = _exact_sell_revenue(item, current_inv, qty)

    # Strictly-future peak step: if step % 4 == 1, compare against next peak step + 4
    next_peak = get_next_peak_step(step, strictly_future=True)

    inv_low = float(current_inv)
    inv_base = float(current_inv)
    inv_high = float(current_inv)

    for r in range(step, next_peak):
        phi = r % 4
        mu = float(st['flow_ema'][item][phi])
        sigma = math.sqrt(max(0.0, float(st['flow_var'][item][phi])))
        d_town = get_step_town_drain(item, r, town_shops)

        flow_low = mu - 1.0 * sigma
        flow_base = mu
        flow_high = mu + 1.5 * sigma

        inv_low = max(0.0, inv_low + flow_low - d_town)
        inv_base = max(0.0, inv_base + flow_base - d_town)
        inv_high = max(0.0, inv_high + flow_high - d_town)

    r_low, _ = _exact_sell_revenue(item, int(round(inv_low)), qty)
    r_base, _ = _exact_sell_revenue(item, int(round(inv_base)), qty)
    r_high, _ = _exact_sell_revenue(item, int(round(inv_high)), qty)

    # Downside-weighted risk evaluation (Q_0.20): higher rival flow -> higher market inventory -> lower revenue
    v_wait_risk = 0.20 * r_low + 0.50 * r_base + 0.30 * r_high
    return v_exec, v_wait_risk


def _search_best_marginal_quantity(item, available_qty, current_inv, step, town_shops, st,
                                   projected_cash, required_cash, projected_shed_count):
    if available_qty <= 0:
        return 0, 0.0, 0

    overhang = max(0, projected_shed_count - 85)
    deficit = max(0.0, required_cash - projected_cash)
    base_p = _BASE_PRICES.get(item, 50)

    best_q = 0
    best_v_exec = 0
    curr_i = current_inv
    total_rev = 0

    # Exhaustive marginal search over candidate quantities 1..available_qty
    for q in range(1, available_qty + 1):
        p = _exact_market_price(item, curr_i)
        if p > 1:
            curr_i += 1
        total_rev += p

        # Evaluate marginal viability:
        # 1. Capacity overflow (shed > 85) or Cash deficit (survival needs): always sell
        # 2. Healthy marginal price: if p >= max(2, int(base_p * 0.30)), sell
        # 3. Drain peak (%4 == 1) or end-of-season (>= 700): always sell
        # 4. Otherwise: price crashed, defer tail units for future town drain recovery
        # NOTE (tape-tested 2026-09-22): raising this floor for premiums backfires.
        # Premium crashes here are structural (MILK 179->5 monotonically), not
        # cyclical, so withheld stock strands into the step>=710 terminal dump at
        # floor prices instead of selling early-high. Keep the uniform floor.
        if overhang >= q or deficit > total_rev:
            best_q = q
            best_v_exec = total_rev
        elif p >= max(2, int(base_p * 0.30)):
            best_q = q
            best_v_exec = total_rev
        elif step % 4 == 1 or step >= 700:
            best_q = q
            best_v_exec = total_rev
        else:
            break

    _SUB40C_REPORT['q_star_optimizations'] += 1
    if best_q > 0:
        val = float(best_v_exec) + 50.0
        return best_q, val, best_v_exec
    return 0, 0.0, 0


def _calculate_required_liquidity(farm_tiles, shed, step):
    live_animals = 0
    for row in farm_tiles:
        for tile in row:
            if isinstance(tile, dict) and tile.get('animal'):
                live_animals += 1
    feed_need = live_animals * 25.0
    wage_need = 300.0
    seed_need = 150.0
    safety = 500.0 if step < 200 else 300.0
    return feed_need + wage_need + seed_need + safety


def _mpc_town_demand(obs, step):
    count = sum(shop in _PUMP_CONSUMERS for shop in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return count + (1 if step % 24 == 0 else 0)


def _wheat_price(curr_inv, params=None):
    return _exact_market_price('WHEAT', curr_inv, params)


def _simulate_lockstep_round_trip(inv_start, q, q_opp_buy, q_opp_sell, d_town, seat, params):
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

    q_opp_buy = int(round(st['rival_buy_hat'])) if conf > 0.5 else 0
    q_opp_sell = int(round(st['rival_sell_hat'])) if conf > 0.5 else 0
    # No phantom-rival fallback: assuming a 40/40 rival pump without strong
    # evidence self-justifies entries vs opponents that never pump wheat
    # (loss ep.112014364: opp bought 193 wheat all game while we bought 6548).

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

        # Per-unit hurdle: a round trip must earn >= $1/unit ex ante, otherwise
        # it burns queue slots and cash for churn (realized +$3.4/unit gross on
        # 6548 units still lost the game on opportunity cost).
        if score > best_score and expected_pi >= max(25.0, 1.0 * q):
            best_score = score
            best_q = q

    return best_q


def _exact_order_cost(o, bank, unlocked_quads, hires_today, market_inv, prices):
    op = o[0]
    if op == 'BUY_LAND':
        extra = max(0, len(unlocked_quads) - 1)
        return (1000, 2000, 4000)[min(2, extra)] if extra < 3 else float('inf')
    elif op == 'BUY_ANIMAL':
        animal = o[1] if len(o) > 1 else 'GOOSE'
        qty = int(o[2]) if len(o) > 2 else 1
        unit_cost = {'GOOSE': 300, 'COW': 400, 'SHEEP': 500}.get(animal, 400)
        return unit_cost * qty
    elif op == 'HIRE':
        return _fib(hires_today)
    elif op == 'BUY_SEED':
        crop = o[1] if len(o) > 1 else 'WHEAT'
        qty = int(o[2]) if len(o) > 2 else 1
        unit_cost = {'WHEAT': 10, 'CARROT': 20, 'TOMATO': 50, 'STRAWBERRY': 100, 'MELON': 80}.get(crop, 20)
        return unit_cost * qty
    elif op == 'BUY_PRODUCT':
        item = o[1] if len(o) > 1 else 'WHEAT'
        qty = int(o[2]) if len(o) > 2 else 1
        if item == 'FERTILIZER':
            return 100 * qty
        else:
            inv = int(market_inv.get(item, 10000))
            cost = 0
            for _ in range(qty):
                cost += _exact_market_price(item, inv)
                inv = max(0, inv - 1)
            return cost
    return 0


def _satisfy_funding_dependencies(selected, cash, unlocked_quads, hires_today, market_inv, prices):
    running_bank = float(cash)
    curr_inv = dict(market_inv)
    curr_hires = int(hires_today)
    curr_quads = list(unlocked_quads)

    remaining = [list(o) for o in selected]
    final_sequence = []

    while remaining:
        cand = remaining[0]
        cost = _exact_order_cost(cand, running_bank, curr_quads, curr_hires, curr_inv, prices)
        if cand[0] == 'SELL' or running_bank >= cost:
            order = remaining.pop(0)
            final_sequence.append(order)
            if order[0] == 'SELL' and len(order) >= 3 and order[1] in curr_inv:
                rev, new_i = _exact_sell_revenue(order[1], curr_inv[order[1]], int(order[2]))
                curr_inv[order[1]] = new_i
                running_bank += rev
            else:
                running_bank -= cost
                if order[0] == 'HIRE':
                    curr_hires += 1
                elif order[0] == 'BUY_LAND':
                    curr_quads.append("EXTRA")
                elif order[0] == 'BUY_PRODUCT' and len(order) >= 3 and order[1] in curr_inv:
                    curr_inv[order[1]] = max(0, curr_inv[order[1]] - int(order[2]))
        else:
            # Look for subsequent funding SELL in remaining orders
            sell_idx = next((i for i, o in enumerate(remaining) if o[0] == 'SELL'), None)
            if sell_idx is not None:
                funding_sale = remaining.pop(sell_idx)
                final_sequence.append(funding_sale)
                if len(funding_sale) >= 3 and funding_sale[1] in curr_inv:
                    rev, new_i = _exact_sell_revenue(funding_sale[1], curr_inv[funding_sale[1]], int(funding_sale[2]))
                    curr_inv[funding_sale[1]] = new_i
                    running_bank += rev
                _SUB40C_REPORT['dependency_dag_edges'] += 1
            else:
                # If cand is survival feed, NEVER DROP IT!
                is_survival = (cand[0] == 'BUY_PRODUCT' and len(cand) >= 2 and cand[1] == 'WHEAT')
                if is_survival:
                    order = remaining.pop(0)
                    final_sequence.append(order)
                    running_bank -= cost
                else:
                    # Infeasible discretionary purchase: prune order rather than allowing negative bank balance!
                    remaining.pop(0)
                    _SUB40C_REPORT['infeasible_buys_pruned'] += 1

    return final_sequence


def _sub40c_compile_orders(raw_market, projected_stock, step, prices, market_inv,
                           cash, required_cash, town_shops, farm_tiles, unlocked_quads, hires_today, st):
    # 0. Sub-24 Opening Guard (preserves calibrated early washes and hires)
    if step < 24:
        return raw_market[:10]

    # 1. State setup
    state_bank = float(cash)
    state_shed = dict(projected_stock)
    state_market_inv = {p: int(market_inv.get(p, 10000)) for p in _ALL_PRODUCTS}
    state_hires = int(hires_today)
    state_quads = list(unlocked_quads)

    # 2. Normalize raw orders & Reconcile persistent deferred sales
    raw_intents = []
    for slot_idx, raw in enumerate(raw_market):
        if not raw or not isinstance(raw, (list, tuple)) or len(raw) < 1:
            continue
        order = list(raw)
        op = order[0]
        item = order[1] if len(order) > 1 else None
        qty = int(order[2]) if len(order) > 2 else 1
        source = 'PUMP_ENTRY' if (op == 'BUY_PRODUCT' and item == 'WHEAT' and qty == st.get('requested_entry') and st.get('entry_step') == step) else 'ROUTE'
        raw_intents.append({
            'op': op,
            'item': item,
            'qty': qty,
            'raw_order': order,
            'slot_idx': slot_idx,
            'source': source,
        })

    # Reconcile persistent deferred sales with deadlines
    for d in st.get('deferred_sales', []):
        item = d['item']
        qty = d['qty']
        deadline = d.get('deadline', 0)
        avail = max(0, int(state_shed.get(item, 0)))
        actual_qty = min(qty, avail)
        if actual_qty > 0 and not any(i['op'] == 'SELL' and i['item'] == item for i in raw_intents):
            raw_intents.append({
                'op': 'SELL',
                'item': item,
                'qty': actual_qty,
                'raw_order': ['SELL', item, actual_qty],
                'slot_idx': 900,
                'source': 'DEFERRED',
                'deadline': deadline,
            })

    # 3. Exact Sequential Inventory Clamping for SELL intents
    sell_stock = dict(state_shed)
    valid_intents = []
    for intent in raw_intents:
        if intent['op'] == 'SELL':
            item = intent['item']
            req = intent['qty']
            if req <= 0:
                continue
            if req >= 900 or step >= 710 or item not in _EQ_ITEMS:
                valid_intents.append(intent)
                continue
            avail = max(0, int(sell_stock.get(item, 0)))
            qty = min(req, avail)
            sell_stock[item] = avail - qty
            if qty > 0:
                intent['qty'] = qty
                intent['raw_order'][2] = qty
                valid_intents.append(intent)
        else:
            valid_intents.append(intent)

    # 4. Classify Intents into MUST, CRITICAL, OPTIONAL
    must_intents = []
    other_intents = []

    for intent in valid_intents:
        op = intent['op']
        item = intent['item']
        req = intent['qty']
        source = intent.get('source')
        is_must = False

        # Confirmed pump unwind
        if op == 'SELL' and item == 'WHEAT' and st['pending_unwind'] > 0:
            is_must = True
            intent['unwind'] = True
        # Survival feed: route BUY_PRODUCT WHEAT (NOT speculative pump entry!)
        elif op == 'BUY_PRODUCT' and item == 'WHEAT' and source == 'ROUTE':
            is_must = True
        # Route liquidation dump orders (req >= 900 or end of season)
        elif op == 'SELL' and (req >= 900 or step >= 710):
            is_must = True

        if is_must:
            intent['priority'] = PRIORITY_SURVIVAL if op == 'BUY_PRODUCT' else PRIORITY_CONFIRMED_PUMP_UNWIND
            intent['must_execute'] = True
            must_intents.append(intent)
        else:
            intent['must_execute'] = False
            other_intents.append(intent)

    # 5. Semantic-only merge of MUST_EXECUTE intents
    merged_must = []
    for intent in must_intents:
        merged = False
        for m in merged_must:
            if m['op'] == intent['op'] and m['item'] == intent['item']:
                m['qty'] += intent['qty']
                m['raw_order'][2] = m['qty']
                merged = True
                break
        if not merged:
            merged_must.append(intent)

    # Hard invariant assertion: NEVER truncate MUST_EXECUTE
    if len(merged_must) > 10:
        _SUB40C_REPORT['must_execute_overflow'] += 1
        # The raise below aborts this layer's market (the agent falls back to
        # the parent action), so every confirmed pump-unwind sell in the
        # batch loses its slot -- count them as evictions. This is the sub40c
        # counterpart of the legacy `_force_unwind` eviction counter.
        _SUB40C_REPORT['unwind_evictions'] += sum(
            1 for m in merged_must if m.get('unwind'))
        raise RuntimeError(f"MUST_EXECUTE exceeds market capacity: {len(merged_must)} > 10")

    _SUB40C_REPORT['must_execute_count'] += len(merged_must)

    # 6. Apply all MUST intents first to projected state
    selected = []
    for m in merged_must:
        order = list(m['raw_order'])
        if m['op'] == 'SELL' and m['item'] in state_market_inv:
            # Structural fix: clamp to projected availability. The engine can
            # only fill min(requested, available); booking phantom revenue for
            # SELL 999 dumps corrupts every downstream selection in this compile.
            avail_now = max(0, int(state_shed.get(m['item'], 0)))
            qty = min(int(m['qty']), avail_now)
            if qty <= 0:
                _SUB40C_REPORT['must_zero_clamped'] = _SUB40C_REPORT.get('must_zero_clamped', 0) + 1
                continue
            if qty < int(m['qty']):
                _SUB40C_REPORT['must_clamped'] = _SUB40C_REPORT.get('must_clamped', 0) + 1
            order[2] = qty
            m['qty'] = qty
        selected.append({
            'order': order,
            'slot_idx': m['slot_idx'],
            'source': m.get('source'),
            'unwind': bool(m.get('unwind')),
        })
        if m['op'] == 'SELL' and m['item'] in state_market_inv:
            rev, new_i = _exact_sell_revenue(m['item'], state_market_inv[m['item']], m['qty'])
            state_market_inv[m['item']] = new_i
            state_bank += rev
            state_shed[m['item']] = max(0, state_shed.get(m['item'], 0) - m['qty'])
        elif m['op'] == 'BUY_PRODUCT' and m['item'] in state_market_inv:
            cost = _exact_order_cost(m['raw_order'], state_bank, state_quads, state_hires, state_market_inv, prices)
            state_bank -= cost
            state_market_inv[m['item']] = max(0, state_market_inv[m['item']] - m['qty'])
            state_shed[m['item']] = state_shed.get(m['item'], 0) + m['qty']

    # 7. Stateful Marginal Candidate Selection Loop
    intent_pool = [dict(i) for i in other_intents]

    while len(selected) < 10 and intent_pool:
        best_candidate = None
        best_intent_idx = -1
        shed_count = sum(state_shed.values())

        for idx, intent in enumerate(intent_pool):
            op = intent['op']
            item = intent['item']
            qty = intent['qty']

            if op == 'SELL':
                avail = max(0, int(state_shed.get(item, 0)))
                if avail <= 0:
                    continue

                if LITE_MODE or item not in _EQ_ITEMS:
                    # Lite: execute at requested quantity clamped to availability.
                    # No marginal deferral, no persistent deferred sales.
                    q_exec = min(qty, avail)
                    v_exec, _ = _exact_sell_revenue(item, state_market_inv[item], q_exec)
                    val = float(v_exec) + 200.0 if item not in _EQ_ITEMS else float(v_exec) + 50.0
                    if val > 0:
                        if best_candidate is None or val > best_candidate['value']:
                            best_candidate = {
                                'order': ['SELL', item, q_exec],
                                'item': item,
                                'qty': q_exec,
                                'value': val,
                                'is_critical': (shed_count > 85 or state_bank < required_cash),
                                'op': 'SELL',
                                'slot_idx': intent['slot_idx'],
                                'source': intent.get('source'),
                            }
                            best_intent_idx = idx
                elif item in _EQ_ITEMS:
                    # Marginal quantity optimization
                    q_star, marginal_val, v_exec = _search_best_marginal_quantity(
                        item=item,
                        available_qty=avail,
                        current_inv=state_market_inv[item],
                        step=step,
                        town_shops=town_shops,
                        st=st,
                        projected_cash=state_bank,
                        required_cash=required_cash,
                        projected_shed_count=shed_count,
                    )
                    if q_star > 0 and marginal_val > 0:
                        if best_candidate is None or marginal_val > best_candidate['value']:
                            best_candidate = {
                                'order': ['SELL', item, q_star],
                                'item': item,
                                'qty': q_star,
                                'value': marginal_val,
                                'is_critical': (shed_count > 85 or state_bank < required_cash),
                                'op': 'SELL',
                                'slot_idx': intent['slot_idx'],
                                'source': intent.get('source'),
                            }
                            best_intent_idx = idx
                else:
                    # Non-produce (FERTILIZER or route dumps): sell immediately at requested quantity
                    q_exec = min(qty, avail)
                    v_exec, _ = _exact_sell_revenue(item, state_market_inv[item], q_exec)
                    val = float(v_exec) + 200.0  # High priority route liquidity sale
                    if val > 0:
                        if best_candidate is None or val > best_candidate['value']:
                            best_candidate = {
                                'order': ['SELL', item, q_exec],
                                'item': item,
                                'qty': q_exec,
                                'value': val,
                                'is_critical': True,
                                'op': 'SELL',
                                'slot_idx': intent['slot_idx'],
                                'source': intent.get('source'),
                            }
                            best_intent_idx = idx

            else:
                # Buy intent (BUY_LAND, HIRE, BUY_ANIMAL, BUY_SEED, PUMP_ENTRY)
                cost = _exact_order_cost(intent['raw_order'], state_bank, state_quads, state_hires, state_market_inv, prices)
                val = 50.0 if state_bank >= cost else -10.0
                if val > 0:
                    if best_candidate is None or val > best_candidate['value']:
                        best_candidate = {
                            'order': list(intent['raw_order']),
                            'item': item,
                            'qty': qty,
                            'value': val,
                            'is_critical': False,
                            'op': op,
                            'slot_idx': intent['slot_idx'],
                            'source': intent.get('source'),
                        }
                        best_intent_idx = idx

        if best_candidate is None or best_candidate['value'] <= 0:
            break

        selected.append({
            'order': best_candidate['order'],
            'slot_idx': best_candidate['slot_idx'],
            'source': best_candidate.get('source'),
        })
        if best_candidate['is_critical']:
            _SUB40C_REPORT['critical_admitted'] += 1
        else:
            _SUB40C_REPORT['optional_admitted'] += 1

        # Update projected state
        op = best_candidate['op']
        item = best_candidate['item']
        qty = best_candidate['qty']
        if op == 'SELL':
            rev, new_i = _exact_sell_revenue(item, state_market_inv[item], qty)
            state_market_inv[item] = new_i
            state_bank += rev
            state_shed[item] = max(0, state_shed.get(item, 0) - qty)
        else:
            cost = _exact_order_cost(best_candidate['order'], state_bank, state_quads, state_hires, state_market_inv, prices)
            state_bank -= cost
            if op == 'HIRE':
                state_hires += 1
            elif op == 'BUY_LAND':
                state_quads.append('EXTRA')
            elif op == 'BUY_PRODUCT':
                state_market_inv[item] = max(0, state_market_inv[item] - qty)
                state_shed[item] = state_shed.get(item, 0) + qty

        # Remove or reduce intent from pool
        chosen_intent = intent_pool[best_intent_idx]
        if chosen_intent['op'] == 'SELL' and chosen_intent['qty'] > qty:
            chosen_intent['qty'] -= qty
            chosen_intent['raw_order'][2] = chosen_intent['qty']
        else:
            intent_pool.pop(best_intent_idx)

    # 8. Persistent Deferral: record remaining unselected produce sales with deadlines
    # LITE_MODE: no deferred sales. Unselected intents simply drop; every sale
    # executes at requested (availability-clamped) quantity when selected.
    deferred = []
    if not LITE_MODE:
        next_peak_deadline = get_next_peak_step(step, strictly_future=False)
        # A leftover produce sale is critical under the same test the selection
        # loop applies to candidates (shed above cap or cash below required
        # liquidity), evaluated on the final projected state. The split mirrors
        # critical_admitted / optional_admitted so neither counter masks the other.
        critical = sum(state_shed.values()) > 85 or state_bank < required_cash
        for intent in intent_pool:
            if intent['op'] == 'SELL' and intent['item'] in _EQ_ITEMS:
                avail = max(0, int(state_shed.get(intent['item'], 0)))
                if avail > 0:
                    deferred.append({
                        'item': intent['item'],
                        'qty': min(intent['qty'], avail),
                        'step': step,
                        'deadline': next_peak_deadline,
                    })
                    if critical:
                        _SUB40C_REPORT['critical_deferred'] += 1
                    else:
                        _SUB40C_REPORT['optional_deferred'] += 1
    st['deferred_sales'] = deferred

    # Sort selected by original slot_idx to preserve market slot topology
    selected.sort(key=lambda x: x['slot_idx'])

    # Merge adjacent identical sells to conserve slots without changing semantics
    dense_orders = []
    for item in [x['order'] for x in selected]:
        if dense_orders and item and dense_orders[-1] and item[0] == 'SELL' and dense_orders[-1][0] == 'SELL' and len(item) >= 3 and len(dense_orders[-1]) >= 3 and item[1] == dense_orders[-1][1]:
            dense_orders[-1][2] = int(dense_orders[-1][2]) + int(item[2])
            _SUB40C_REPORT['merged_sales'] += 1
        else:
            dense_orders.append(list(item))

    # 9. Topologically order funding dependencies & prune infeasible purchases
    final_orders = _satisfy_funding_dependencies(
        selected=dense_orders,
        cash=cash,
        unlocked_quads=unlocked_quads,
        hires_today=hires_today,
        market_inv=market_inv,
        prices=prices,
    )

    return final_orders[:10]


def _sub40_controller(obs, action, st):
    result = dict(action)
    step = int(obs['step'])
    day = step // 24
    seat = int(obs['player'])
    farm = obs['farms'][seat]
    private = obs['private']
    shed = private.get('shed', {}) or {}
    prices = obs['market']['prices']
    town_shops = obs['town'].get('unlocked_shops', []) or []
    market_inv = obs['market'].get('inventory', {}) or {}
    unlocked_quads = farm.get('unlocked_quadrants', []) or []
    hires_today = int(farm.get('hires_today', 0) or 0)

    # 1. Update opponent flow tracking net of own fills and town drain
    _sub40c_flow_update(obs, st)

    if LITE_MODE:
        # Market-only shadow: farmer/hands pass through byte-identical to the
        # parent action. Worker surgery (repairs, accelerated deposits, seed
        # guard) is skipped; downstream projections therefore operate on the
        # parent's own worker plan. See sub42 layer notes.
        result['farmer'] = list(action.get('farmer') or ['PASS'])
        result['hands'] = [list(h) for h in action.get('hands') or []]
        positions = [farm['farmer'], *farm['hands']]
        workers = [list(result.get('farmer') or ['PASS']), *[list(h) for h in result.get('hands') or []]]
        workers += [['PASS']] * (len(positions) - len(workers))
        accelerated = {}
    else:
        # 2. Field worker repairs & accelerated perishable offloading
        positions = [farm['farmer'], *farm['hands']]
        workers = [list(result.get('farmer') or ['PASS']), *[list(h) for h in result.get('hands') or []]]
        workers += [['PASS']] * (len(positions) - len(workers))

        accelerated = {}
    # LITE_MODE: the worker-surgery loop below is skipped entirely (empty
    # iterator); farmer/hands stay exactly as the parent issued them.
    _surgery_actors = range(min(len(workers), len(positions))) if not LITE_MODE else []
    for actor in _surgery_actors:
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
                _SUB40C_REPORT['animal_repairs'] += 1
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
                    _SUB40C_REPORT['perishable_deposits'] += 1
                    break

    # 3. Sequential Seed Feasibility Guard (skipped in LITE_MODE: parent owns workers)
    if not LITE_MODE:
        remaining_seeds = dict(private['seeds'])
        for actor, cmd in enumerate(workers):
            if cmd and cmd[0] == 'PLANT' and len(cmd) > 1:
                crop = cmd[1]
                if remaining_seeds.get(crop, 0) > 0:
                    remaining_seeds[crop] -= 1
                else:
                    workers[actor] = ['PASS']
                    _SUB40C_REPORT['seed_shortfalls'] += 1

    result['farmer'], result['hands'] = workers[0], workers[1:]
    market = [list(o) for o in (result.get('market') or [])]

    # 4. Bounded sell of newly deposited goods
    if accelerated:
        stock = projected_shed(result, FarmView(obs))
        for item, qty in accelerated.items():
            if int(prices.get(item, 0)) >= 2:
                planned = sum(max(0, int(o[2])) for o in market if len(o) >= 3 and o[:2] == ['SELL', item])
                avail = min(qty, max(0, int(stock.get(item, 0)) - planned))
                if avail > 0 and len(market) < 10:
                    market.append(['SELL', item, avail])

    # 5. Two-Stage Pump Entry Fill Reconciliation
    current_wheat = int(shed.get('WHEAT', 0))
    if st['entry_step'] == step - 1 and st['requested_entry'] > 0:
        actual_bought = max(0, current_wheat - st['entry_pre_market_wheat'])
        st['held'] = min(st['requested_entry'], actual_bought)
        st['bought_step'] = step - 1 if st['held'] > 0 else -1
        st['requested_entry'] = 0
        st['entry_step'] = -1

    # 6. Pump Unwind State Machine with Partial Fill Reconciliation
    if st['pending_unwind'] > 0:
        confirmed_sell_fill = max(0, st['shed_before'] - current_wheat)
        confirmed = min(st['pending_unwind'], confirmed_sell_fill)
        st['held'] = max(0, st['held'] - confirmed)
        st['pending_unwind'] -= confirmed
        if st['pending_unwind'] == 0:
            st['bought_step'] = -1
        else:
            st['unwind_step'] = step

    if st['bought_step'] == step - 1 and st['held'] > 0:
        held_actual = min(st['held'], current_wheat)
        if held_actual > 0:
            market.append(['SELL', 'WHEAT', held_actual])
            st['pending_unwind'] = held_actual
            st['shed_before'] = current_wheat
            st['unwind_step'] = step
            st['bought_step'] = -1
            _SUB40C_REPORT['unwind_sells'] += 1
            _SUB40C_REPORT['unwind_units'] += held_actual

    # 7. Profit-Optimized Wheat Pump Entry
    can_pump = (step >= _PUMP_FROM and step <= _PUMP_TO and step % 4 == 0 and step % 24 != 0)
    has_wheat_order = any(len(o) >= 3 and o[1] == 'WHEAT' and o[0] in ('SELL', 'BUY_PRODUCT') for o in market)
    # Real goods first: a wheat round trip costs queue slots and cash. While
    # premium stock waits (or deferred crash sales are pending), pumping wheat
    # crowds out the sales that actually win games (ep.112014364).
    # Real goods first: a wheat round trip costs queue slots and cash. While
    # premium stock waits (or deferred crash sales are pending), pumping wheat
    # crowds out the sales that actually win games (ep.112014364).
    _premium_waiting = 0
    try:
        _entry_stock = projected_shed(result, FarmView(obs))
        _premium_waiting = sum(int(_entry_stock.get(p, 0) or 0) for p in ('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG'))
    except Exception:
        _premium_waiting = 0
    _has_deferred = bool(st.get('deferred_sales'))
    if can_pump and (_has_deferred or _premium_waiting >= 15):
        _SUB40C_REPORT['pump_skips'] += 1
        can_pump = False
    if can_pump and len(market) < 10 and not has_wheat_order and st['bought_step'] == -1 and st['pending_unwind'] == 0 and st['requested_entry'] == 0:
        stock_proj = projected_shed(result, FarmView(obs))
        shed_reserve = _get_shed_reserve(step)
        cash_reserve = _get_cash_reserve(step)

        room = max(0, 100 - sum(stock_proj.values()) - shed_reserve)
        price_wheat_est = int(prices.get('WHEAT', 25)) + 3
        cash_limit = max(0, int((float(farm['money']) - cash_reserve) / max(1, price_wheat_est)))

        q_star = _optimize_wheat_volume(obs, st, seat, step, room, cash_limit)
        if q_star > 0:
            market.append(['BUY_PRODUCT', 'WHEAT', q_star])
            st['requested_entry'] = q_star
            st['entry_pre_market_wheat'] = int(stock_proj.get('WHEAT', 0))
            st['entry_step'] = step
            st['shed_before'] = current_wheat
            _SUB40C_REPORT['pump_buys'] += 1
            _SUB40C_REPORT['pump_units'] += q_star
        else:
            _SUB40C_REPORT['pump_skips'] += 1

    # 8. Sub 40C Stateful Marginal Economic Compiler
    stock_proj = projected_shed(result, FarmView(obs))
    required_cash = _calculate_required_liquidity(farm['tiles'], shed, step)
    result['market'] = _sub40c_compile_orders(
        raw_market=market,
        projected_stock=stock_proj,
        step=step,
        prices=prices,
        market_inv=market_inv,
        cash=float(farm['money']),
        required_cash=required_cash,
        town_shops=town_shops,
        farm_tiles=farm['tiles'],
        unlocked_quads=unlocked_quads,
        hires_today=hires_today,
        st=st,
    )

    # 9. Record actual market order commitments for rival fill reconstruction
    for o in result['market']:
        if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] in _ALL_PRODUCTS:
            st['prev_own_buys'][o[1]] = st['prev_own_buys'].get(o[1], 0) + int(o[2])
        elif len(o) >= 3 and o[0] == 'SELL' and o[1] in _ALL_PRODUCTS:
            st['prev_own_sells'][o[1]] = st['prev_own_sells'].get(o[1], 0) + int(o[2])

    return result


# --- merged telemetry ---------------------------------------------------
# Each stitched layer exports only its own report on `agent.telemetry`, so the
# final export masked every parent counter: the legacy chain ends at
# `_ALT_REPORT`, and intermediate reports such as `_V44Y_REPORT` hang off
# their own wrappers. Capture live references to the module-level report
# dicts -- they are mutated in place and never rebound -- and nest them under
# their names inside this layer's exported report. This layer's counters stay
# flat on top (the exported object identity is unchanged, so import-time
# readers such as overlay_main keep working); parent layers become reachable
# as e.g. telemetry['_V44Y_REPORT']['v44y_reorder_turns'].
_PARENT_TELEMETRY = {
    _name: _value
    for _name, _value in globals().items()
    if _name.lower().endswith(("_report", "_stats"))
    and isinstance(_value, dict)
    and _value is not _SUB40C_REPORT
}
_SUB40C_TELEMETRY = _SUB40C_REPORT


def _refresh_telemetry():
    """Nest parent-layer report dicts into the exported telemetry (idempotent)."""
    for _name, _report in _PARENT_TELEMETRY.items():
        _SUB40C_TELEMETRY[_name] = _report
    if 'agent' in globals():
        globals()['agent'].telemetry = _SUB40C_TELEMETRY
    return _SUB40C_TELEMETRY


def agent(observation, configuration=None):
    st = _mpc_state(observation)
    result = _SUB39_PARENT(observation, configuration)
    try:
        return _sub40_controller(observation, result, st)
    except Exception:
        _SUB40C_REPORT['mpc_errors'] += 1
        if DEBUG:
            # Development aid: surface the traceback this handler masks.
            raise
        return result


agent.telemetry = _refresh_telemetry()




