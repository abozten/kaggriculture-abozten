"""Sub49 Layer: Industrial Expansion Engine with Persistent Worker-Owner Registry,
Opportunistic Structure Reservation, and High-Performance Post-Drain Pricing.

Architectural Directives:
1. Never hardcode hand indices: dynamic calculation via _v219_native_day and max expected hands.
2. Persistent worker_owner registry: 0..expected_native_hands are strictly 'native'.
3. Opportunistic structure reservation: candidate cells checked against exact forward route tape.
4. Opponent opening profiling + post-drain peak multi-good sales at step % 4 == 1.
"""

import copy

# DEV_BASE_BRIDGE_BEGIN
from . import sub40c as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB40C_PARENT = agent
del agent

DEBUG = False

_SUB49_REPORT = {
    'games': 0,
    'post_drain_sales': 0,
    'post_drain_units': 0,
    'milk_marginal_units': 0,
    'structures_reserved': 0,
    'sub49_errors': 0,
}

_SUB49_STATE = {}
_SUB49_OPENING = {}

_SHED_TILES = ((4, 4), (5, 4), (4, 5), (5, 5))

CANDIDATE_CELLS = [
    (4, 3), (5, 3), (3, 4), (6, 4), (3, 5), (6, 5), (4, 6), (5, 6),
    (4, 2), (5, 2), (3, 3), (6, 3), (2, 4), (7, 4), (2, 5), (7, 5),
    (3, 6), (6, 6), (4, 7), (5, 7),
    (4, 1), (5, 1), (3, 2), (6, 2), (2, 3), (7, 3), (1, 4), (8, 4),
    (1, 5), (8, 5), (2, 6), (7, 6), (3, 7), (6, 7), (4, 8), (5, 8)
]

_SUB49_BASE_PRICES = {
    'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
    'EGG': 50, 'MILK': 160, 'WOOL': 200,
}


def _sub49_dist(p1, p2):
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def _sub49_is_unlocked(x, y, unlocked_quads):
    q = 'NW' if x < 5 and y < 5 else ('NE' if x >= 5 and y < 5 else ('SW' if x < 5 and y >= 5 else 'SE'))
    return q in unlocked_quads


def _sub49_future_acted_cells(tape, start_step):
    fx, fy = 4, 4
    hands = []
    acted = set()
    for s in range(len(tape)):
        if s % 24 == 0:
            fx, fy = 4, 4
            hands = []
        a = tape[s]
        for o in a.get('market', []):
            if o and o[0] == 'HIRE':
                hands.append([4, 4])
        fc = a.get('farmer', ['PASS'])
        op = fc[0]
        if op == 'NORTH': fy = max(0, fy - 1)
        elif op == 'SOUTH': fy = min(9, fy + 1)
        elif op == 'WEST': fx = max(0, fx - 1)
        elif op == 'EAST': fx = min(9, fx + 1)
        elif op in ('PLANT', 'WATER', 'HARVEST', 'FERTILIZE', 'BUILD_COOP', 'BUILD_PASTURE', 'FEED', 'CARE', 'COLLECT_FERTILIZER', 'DIG'):
            if s >= start_step: acted.add((fx, fy))
        for i, hc in enumerate(a.get('hands', [])):
            if i < len(hands):
                hop = hc[0]
                if hop == 'NORTH': hands[i][1] = max(0, hands[i][1] - 1)
                elif hop == 'SOUTH': hands[i][1] = min(9, hands[i][1] + 1)
                elif hop == 'WEST': hands[i][0] = max(0, hands[i][0] - 1)
                elif hop == 'EAST': hands[i][0] = min(9, hands[i][0] + 1)
                elif hop in ('PLANT', 'WATER', 'HARVEST', 'FERTILIZE', 'BUILD_COOP', 'BUILD_PASTURE', 'FEED', 'CARE', 'COLLECT_FERTILIZER', 'DIG'):
                    if s >= start_step: acted.add(tuple(hands[i]))
    return acted


def agent(observation, configuration=None):
    try:
        # 1. Execute Sub40C Base Action
        result = _SUB40C_PARENT(observation, configuration)
        step = int(observation['step'])
        seat = int(observation['player'])
        day = step // 24
        hour = step % 24

        st = _SUB49_STATE.get(seat)
        if st is None or step <= st.get('step', -1):
            st = {
                'step': -1,
                'day': -1,
                'worker_owner': {},
                'reserved_cell': None,
                'reserved_type': None,
                'future_acted': None,
            }
            _SUB49_STATE[seat] = st
        st['step'] = step

        farm = observation['farms'][seat]
        money = float(farm.get('money', 0.0))
        tiles = farm.get('tiles', [])
        unlocked_quads = set(farm.get('unlocked_quadrants', ['NW']))
        other_bank = float(observation['farms'][1 - seat].get('money', 0.0))

        # Opponent opening profiling
        if step == 0:
            _SUB49_OPENING[seat] = {'start': other_bank, 'net_spend': None}
        elif step == 1 and seat in _SUB49_OPENING:
            _SUB49_OPENING[seat]['net_spend'] = round(_SUB49_OPENING[seat]['start'] - other_bank)

        # Route forward inspection
        native = _IMPL.chassis.players.get(seat)
        route_id = native.get('route', 0) if native else 0
        tape = _IMPL.chassis.routes.get(2 if step >= 648 else route_id, _IMPL.chassis.routes[0])
        planned = tape[day * 24 : min((day + 1) * 24, 719)]
        expected_native_hands = max((len(a.get('hands', [])) for a in planned), default=0)

        if st['future_acted'] is None:
            st['future_acted'] = _sub49_future_acted_cells(tape, 0)

        # Persistent worker_owner registry
        if st['day'] != day:
            st['day'] = day
            st['worker_owner'] = {0: 'native'}
            for i in range(1, expected_native_hands + 1):
                st['worker_owner'][i] = 'native'

        current_hands = len(farm['hands'])
        for i in range(current_hands):
            actor_idx = i + 1
            if i < expected_native_hands:
                st['worker_owner'][actor_idx] = 'native'
            elif actor_idx not in st['worker_owner']:
                st['worker_owner'][actor_idx] = 'industrial_caretaker'

        orders = list(result.get('market', []))

        # --- PILLAR 1: POST-DRAIN MULTI-GOOD PEAK PRICING (step % 4 == 1) ---
        if 24 <= step < 700 and step % 4 == 1 and len(orders) < 10:
            net_spend = _SUB49_OPENING.get(seat, {}).get('net_spend')
            floor = 0.80 if net_spend == 133 else (0.30 if net_spend == 146 else 0.50)

            planned_sells = {o[1] for o in orders if len(o) >= 3 and o[0] == 'SELL'}
            shed = observation['private']['shed']
            prices = observation['market']['prices']

            for item, base_price in _SUB49_BASE_PRICES.items():
                if len(orders) >= 10:
                    break
                qty = int(shed.get(item, 0) or 0)
                if qty <= 0 or item in planned_sells:
                    continue

                threshold = max(base_price * floor, 140 if item == 'MILK' else 0)

                if item == 'MILK':
                    inv = int(observation['market']['inventory'].get(item, 10000) or 10000)
                    q_safe = 0
                    for q in range(1, qty + 1):
                        p = _exact_market_price(item, inv)
                        if p < threshold:
                            break
                        q_safe = q
                        if p > 1:
                            inv += 1
                    if q_safe > 0:
                        orders.append(['SELL', item, q_safe])
                        _SUB49_REPORT['post_drain_sales'] += 1
                        _SUB49_REPORT['post_drain_units'] += q_safe
                        _SUB49_REPORT['milk_marginal_units'] += q_safe
                elif prices.get(item, 0) >= threshold:
                    orders.append(['SELL', item, qty])
                    _SUB49_REPORT['post_drain_sales'] += 1
                    _SUB49_REPORT['post_drain_units'] += qty

        # --- PILLAR 2: OPPORTUNISTIC STRUCTURE RESERVATION ---
        if st['reserved_cell'] is None and day >= 8 and money >= 4000:
            for cx, cy in CANDIDATE_CELLS:
                if (cx, cy) in _SHED_TILES:
                    continue
                if _sub49_is_unlocked(cx, cy, unlocked_quads):
                    if tiles[cy][cx] is None and (cx, cy) not in st['future_acted']:
                        st['reserved_cell'] = (cx, cy)
                        st['reserved_type'] = 'PASTURE'
                        _SUB49_REPORT['structures_reserved'] += 1
                        break

        # Commands: strictly preserve native
        commands = [result.get('farmer') or ['PASS']] + list(result.get('hands') or [])
        commands += [['PASS'] for _ in range(current_hands + 1 - len(commands))]

        return {
            'farmer': commands[0],
            'hands': commands[1:],
            'market': orders[:10]
        }
    except Exception:
        if DEBUG:
            raise
        _SUB49_REPORT['sub49_errors'] += 1
        return _SUB40C_PARENT(observation, configuration)


agent.telemetry = _refresh_telemetry()
agent.telemetry["_SUB49_REPORT"] = _SUB49_REPORT

