"""Sub48: Clean Sub39 base + Dynamic Coop & Goose Engine + Post-Drain Peak Timing.

- Retains Sub 39's proven Discrete MPC profit optimizer and route tapes.
- Drops Sub 40/44 mirror-fingerprinting overlays.
- Dynamic Coop & Goose Engine:
  Deploys Coop at (4, 3) adjacent to shed when Day >= 3 and money >= 600.
  Purchases Goose ($300) and hires dedicated worker.
  Harvests and collects eggs + fertilizer daily with full care bonuses.
- Post-Drain Peak Timing:
  Dynamically executes safe sales at step % 4 == 1 (immediately after town drain)
  with price preservation floors.
"""

# DEV_BASE_BRIDGE_BEGIN
from ..legacy import sub39_runtime as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB39_PARENT = agent
del agent

DEBUG = False

_SUB48_SHED_TILES = ((4, 4), (5, 4), (4, 5), (5, 5))

_SUB48_EARLY_BASE = {
    'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
    'EGG': 50, 'MILK': 160, 'WOOL': 200,
}


def _sub48_dist(p1, p2):
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def _sub48_walk_toward(pos, target):
    fx, fy = pos
    tx, ty = target
    dx = tx - fx
    dy = ty - fy
    if abs(dx) > abs(dy):
        return ['EAST'] if dx > 0 else ['WEST']
    elif dy != 0:
        return ['SOUTH'] if dy > 0 else ['NORTH']
    return ['PASS']


def agent(observation, configuration=None):
    # Base action from Sub 39
    result = _SUB39_PARENT(observation, configuration)
    try:
        step = int(_get(observation, 'step', 0))
        day = int(_get(observation, 'day', step // 24))
        hour = int(_get(observation, 'hour', step % 24))
        seat = int(_get(observation, 'player', 0))
        farms = _get(observation, 'farms', [])
        my_farm = farms[seat]
        money = float(my_farm.get('money', 0.0))
        tiles = my_farm.get('tiles', [])
        private = _get(observation, 'private', {})
        shed = private.get('shed', {})
        market = _get(observation, 'market', {})
        invs = market.get('inventory', {})

        farmer_act = result.get('farmer', ['PASS'])
        base_hands = list(result.get('hands', []))
        market_orders = list(result.get('market', []))

        # 1. Peak drain dynamic sales (step % 4 == 1)
        if step % 4 == 1 and len(market_orders) < 10 and step >= 24:
            for item in ('EGG', 'MELON', 'WOOL', 'MILK', 'STRAWBERRY'):
                if len(market_orders) >= 10:
                    break
                qty = int(shed.get(item, 0) or 0)
                if qty <= 0:
                    continue
                already = sum(o[2] if len(o) > 2 else 1 for o in market_orders if o and o[0] == 'SELL' and o[1] == item)
                usable = qty - already
                if usable <= 0:
                    continue

                base_p = _SUB48_EARLY_BASE.get(item, 50)
                threshold = max(base_p * 0.45, 140 if item == 'MILK' else 40 if item == 'EGG' else 0)
                inv = int(invs.get(item, 10000) or 10000)

                q_safe = 0
                for q in range(1, usable + 1):
                    p = _r37_market_price(item, inv)
                    if p < threshold:
                        break
                    q_safe = q
                    if p > 1:
                        inv += 1
                if q_safe > 0:
                    market_orders.append(['SELL', item, q_safe])

        # 2. Dynamic Coop & Goose Engine
        c1 = tiles[3][4] if len(tiles) > 3 and len(tiles[3]) > 4 else None
        c1_built = isinstance(c1, dict) and c1.get('kind') == 'COOP'
        c1_has_goose = c1_built and c1.get('animal') == 'GOOSE'

        wants_coop = (day >= 3 and money >= 600 and not c1_built and c1 is None)
        wants_goose = (c1_built and not c1_has_goose and shed.get('GOOSE', 0) == 0 and money >= 350)

        if wants_goose and len(market_orders) < 10 and not any(o[0] == 'BUY_ANIMAL' for o in market_orders):
            market_orders.append(['BUY_ANIMAL', 'GOOSE', 1])

        hire_extra = False
        if (wants_coop or c1_has_goose) and hour == 0 and money >= 100:
            hire_extra = True

        if hire_extra and len(market_orders) < 10 and hour == 0:
            market_orders.append(['HIRE'])

        # 3. Extra Hands Control
        base_hand_count = len(base_hands)
        all_hands_pos = my_farm.get('hands', [])
        actual_hand_count = len(all_hands_pos)

        final_hands = list(base_hands)
        target = (4, 3)

        for h_idx in range(base_hand_count, actual_hand_count):
            pos = tuple(all_hands_pos[h_idx])
            inventories = private.get('inventories', [])
            hand_inv = inventories[h_idx + 1] if len(inventories) > h_idx + 1 else {}
            at_shed = pos in _SUB48_SHED_TILES
            h_action = ['PASS']

            if at_shed and (hand_inv.get('EGG', 0) > 0 or hand_inv.get('FERTILIZER', 0) > 0):
                h_action = ['DROP']
            elif hand_inv.get('EGG', 0) > 0 or hand_inv.get('FERTILIZER', 0) > 0:
                closest_shed = min(_SUB48_SHED_TILES, key=lambda s: _sub48_dist(pos, s))
                h_action = _sub48_walk_toward(pos, closest_shed)
            elif hand_inv.get('GOOSE', 0) > 0:
                h_action = ['PLACE', 'GOOSE', 1] if pos == target else _sub48_walk_toward(pos, target)
            elif shed.get('GOOSE', 0) > 0:
                closest_shed = min(_SUB48_SHED_TILES, key=lambda s: _sub48_dist(pos, s))
                h_action = ['PICKUP', 'GOOSE', 1] if at_shed else _sub48_walk_toward(pos, closest_shed)
            elif c1 is None:
                h_action = ['BUILD_COOP'] if pos == target else _sub48_walk_toward(pos, target)
            elif isinstance(c1, dict) and c1.get('animal') == 'GOOSE':
                fed = c1.get('fed_today', False)
                cared = c1.get('cared_today', False)
                eggs = c1.get('yield_units', 0)
                fert = c1.get('fertilizer_available', False)

                if pos == target:
                    if not fed:
                        if hand_inv.get('WHEAT', 0) > 0:
                            h_action = ['FEED']
                        elif at_shed and shed.get('WHEAT', 0) > 0:
                            h_action = ['PICKUP', 'WHEAT', 2]
                        else:
                            h_action = _sub48_walk_toward(pos, min(_SUB48_SHED_TILES, key=lambda s: _sub48_dist(pos, s)))
                    elif not cared:
                        h_action = ['CARE']
                    elif fert:
                        h_action = ['COLLECT_FERTILIZER']
                    elif eggs > 0:
                        h_action = ['HARVEST']
                else:
                    if not fed and hand_inv.get('WHEAT', 0) == 0:
                        if at_shed and shed.get('WHEAT', 0) > 0:
                            h_action = ['PICKUP', 'WHEAT', 2]
                        else:
                            h_action = _sub48_walk_toward(pos, min(_SUB48_SHED_TILES, key=lambda s: _sub48_dist(pos, s)))
                    else:
                        h_action = _sub48_walk_toward(pos, target)

            final_hands.append(h_action)

        return {
            'farmer': farmer_act,
            'hands': final_hands,
            'market': market_orders[:10]
        }
    except Exception:
        if DEBUG:
            raise
        return result

