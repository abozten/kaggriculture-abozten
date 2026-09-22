"""Independent, observation-driven whole-season candidate policy.

The baseline remains available through ``legacy_agent`` in entrypoint.py. This
policy is deliberately stateless, so games and simulator parity are repeatable.
"""
from .bootstrap import _EXACT_MARKET_PARAMS, _EXACT_SHOPS
from .economics import _exact_buy_cost, _exact_market_price, _exact_sell_revenue

# KAGGLE_BODY_START
_PHASE_ENDS = (6, 12, 18, 24, 30)
_CROPS_NEW = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON')
_ANIMALS_NEW = ('GOOSE', 'COW', 'SHEEP')
_PRODUCTS_NEW = _CROPS_NEW + ('EGG', 'MILK', 'WOOL', 'FERTILIZER')
_CROP_DAYS_NEW = {'WHEAT': (2, 4), 'CARROT': (2, 3), 'TOMATO': (8, 8),
                  'STRAWBERRY': (10, 10), 'MELON': (10, 12)}
_SEED_COST_NEW = {'WHEAT': 10, 'CARROT': 20, 'TOMATO': 50,
                  'STRAWBERRY': 100, 'MELON': 80}
_ANIMAL_COST_NEW = {'GOOSE': 300, 'COW': 400, 'SHEEP': 500}
_SHOP_DEMAND_NEW = {
    'BAKERY': ('EGG', 'WHEAT'), 'PIZZA_SHOP': ('MILK', 'TOMATO', 'WHEAT'),
    'BRUNCH_SPOT': ('EGG', 'WHEAT', 'STRAWBERRY'), 'YARN_STORE': ('WOOL',),
    'ICE_CREAM_SHOP': ('STRAWBERRY', 'MILK', 'WHEAT'), 'PET_CAFE': ('CARROT',),
    'SMOOTHIE_SHOP': ('STRAWBERRY', 'MILK'),
    'FARMERS_MARKET': ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY'),
}
_DEFAULT_PLAN_NEW = {
    'crop_weights': ((0, 4, 0, 0, 2), (0, 4, 0, 0, 2),
                     (0, 5, 2, 0, 0), (0, 6, 1, 0, 0), (0, 8, 0, 0, 0)),
    'animals': ((1, 0, 0), (2, 1, 0), (2, 2, 0), (2, 2, 0), (2, 2, 0)),
    'hands': (3, 5, 6, 6, 5),
    'land': (1, 2, 2, 2, 2),
    'cargo_threshold': 5,
    'sale_delay': 1,
    'opening_wash': 0,
    'care': (1, 1, 1, 1, 0),
    'fertilize': (0, 0, 0, 0, 0),
}
_SELECTED_PLAN_NEW = _DEFAULT_PLAN_NEW
_SEASON_TARGETS_NEW = {}


def _phase_new(day):
    for idx, end in enumerate(_PHASE_ENDS):
        if day < end:
            return idx
    return 4


def _move_new(src, dst):
    if src[0] < dst[0]: return ['EAST']
    if src[0] > dst[0]: return ['WEST']
    if src[1] < dst[1]: return ['SOUTH']
    if src[1] > dst[1]: return ['NORTH']
    return ['PASS']


def _access_new(pos):
    return (pos[0] in (4, 5)) and (pos[1] in (4, 5))


def _nearest_access_new(pos):
    return min(((4, 4), (5, 4), (4, 5), (5, 5)),
               key=lambda p: (abs(pos[0] - p[0]) + abs(pos[1] - p[1]), p[1], p[0]))


def _choose_crop_new(plan, phase, existing, shops, prices, day, rival):
    options = []
    for crop, weight in zip(_CROPS_NEW, plan['crop_weights'][phase]):
        first, mature = _CROP_DAYS_NEW[crop]
        if weight <= 0 or day + first >= 30:
            continue
        demand = 1 + sum(crop in _SHOP_DEMAND_NEW.get(s, ()) for s in shops)
        scarcity = max(0.35, min(1.5, prices.get(crop, 1) / _EXACT_MARKET_PARAMS[crop]['base']))
        value = weight * (1 + 0.15 * demand) * scarcity / ((1 + existing.get(crop, 0)) * (1 + 0.2 * rival.get(crop, 0)))
        if day + mature >= 30:
            value *= 0.7
        options.append((-value, crop))
    return min(options)[1] if options else None


def _market_new(obs, plan, phase, worker_actions, crop, occupied, live, need_hands):
    step = int(obs['step']); day = int(obs['day']); hour = int(obs['hour'])
    farm = obs['farms'][obs['player']]
    private = obs['private']; shops = obs['town'].get('unlocked_shops', ())
    inv = dict(obs['market']['inventory']); stock = dict(private['shed'])
    bank = float(farm['money']); market = []
    for actor, cmd in enumerate(worker_actions):
        if cmd[0] == 'DROP' and actor < len(private['inventories']):
            for item, qty in private['inventories'][actor].items():
                if qty > 0:
                    stock[item] = stock.get(item, 0) + qty
        elif cmd[0] == 'PLACE' and len(cmd) > 1 and cmd[1] in _PRODUCTS_NEW:
            item = cmd[1]; actor_inv = private['inventories'][actor]
            stock[item] = stock.get(item, 0) + min(actor_inv.get(item, 0), int(cmd[2]) if len(cmd) > 2 else 1)

    # Reserve wheat for two feeds per live animal and enough coins for the
    # next day's inputs. Only the remainder may be liquidated.
    wheat_reserve = 0 if step >= 714 else 2 * sum(live.values())
    feed_short = 0 if step >= 714 else max(0, wheat_reserve - stock.get('WHEAT', 0)
                                          - sum(i.get('WHEAT', 0) for i in private['inventories']))
    seed_need = 0 if crop is None else max(0, 3 - private['seeds'].get(crop, 0))
    next_hire_cost = (1, 1, 2, 3, 5, 8, 13, 21, 34, 55)
    planned_hire = sum(next_hire_cost[:min(need_hands, len(next_hire_cost))])
    required = feed_short * max(1, obs['market']['prices'].get('WHEAT', 25)) + seed_need * _SEED_COST_NEW.get(crop, 0) + planned_hire
    opening_reserve = 1100 if day < 5 else 0
    rival_ready = {item: 0 for item in _PRODUCTS_NEW}
    animal_product = {'GOOSE': 'EGG', 'COW': 'MILK', 'SHEEP': 'WOOL'}
    for row in obs['farms'][1 - obs['player']]['tiles']:
        for tile in row:
            if isinstance(tile, dict) and tile.get('yield_units', 0) > 0:
                item = tile.get('crop') or animal_product.get(tile.get('animal'))
                if item in rival_ready:
                    rival_ready[item] += tile['yield_units']

    for item in _PRODUCTS_NEW:
        qty = max(0, int(stock.get(item, 0)))
        if item == 'WHEAT': qty = max(0, qty - wheat_reserve)
        if item == 'FERTILIZER' and plan['fertilize'][phase]: qty = max(0, qty - 2)
        if qty <= 0: continue
        now, _ = _exact_sell_revenue(item, inv[item], qty)
        future_inv = inv[item] + rival_ready[item]
        for future_step in range(step, min(719, step + 4)):
            if future_step % 4 == 0:
                future_inv -= sum((2 if len(_SHOP_DEMAND_NEW.get(s, ())) == 1 else 1)
                                  for s in shops if item in _SHOP_DEMAND_NEW.get(s, ()))
            if future_step % 24 == 0 and item != 'FERTILIZER': future_inv -= 1
        future, _ = _exact_sell_revenue(item, future_inv, qty)
        pressure = sum(stock.values()) >= 85 or bank < required
        if step < 712 and step % 4 != 1 and not pressure and plan['sale_delay'] and future > now + qty:
            continue
        market.append(['SELL', item, qty])
        rev, inv[item] = _exact_sell_revenue(item, inv[item], qty)
        bank += rev; stock[item] -= qty
        if len(market) >= 8: return market

    if feed_short and len(market) < 10:
        room = max(0, 100 - sum(stock.values()))
        qty = min(feed_short, room)
        if qty:
            cost, inv_after = _exact_buy_cost('WHEAT', inv['WHEAT'], qty)
            if bank >= cost:
                market.append(['BUY_PRODUCT', 'WHEAT', qty]); bank -= cost
                inv['WHEAT'] = inv_after; stock['WHEAT'] = stock.get('WHEAT', 0) + qty

    premium_tiles = sum(1 for row in farm['tiles'] for tile in row
                        if isinstance(tile, dict) and tile.get('crop') in ('MELON', 'STRAWBERRY'))
    if plan['fertilize'][phase] and premium_tiles and stock.get('FERTILIZER', 0) < 2 and bank > required + 300 and len(market) < 10:
        qty = min(2 - stock.get('FERTILIZER', 0), 100 - sum(stock.values()))
        if qty > 0:
            cost, after = _exact_buy_cost('FERTILIZER', inv['FERTILIZER'], qty)
            if bank >= cost + required:
                market.append(['BUY_PRODUCT', 'FERTILIZER', qty]); bank -= cost
                inv['FERTILIZER'] = after; stock['FERTILIZER'] = stock.get('FERTILIZER', 0) + qty

    if step < 698 and crop and seed_need and len(market) < 10:
        affordable = min(seed_need, int(max(0, bank - max(planned_hire, opening_reserve)) // _SEED_COST_NEW[crop]))
        if affordable:
            market.append(['BUY_SEED', crop, affordable]); bank -= affordable * _SEED_COST_NEW[crop]

    if step < 650:
        targets = plan['animals'][phase]
        product_for = {'GOOSE': 'EGG', 'COW': 'MILK', 'SHEEP': 'WOOL'}
        first_day = {'GOOSE': 4, 'COW': 8, 'SHEEP': 6}
        interval = {'GOOSE': 1, 'COW': 2, 'SHEEP': 3}
        for animal, target in zip(_ANIMALS_NEW, targets):
            deficit = target - live.get(animal, 0) - stock.get(animal, 0)
            remaining_cycles = max(0, (29 - day - first_day[animal]) // interval[animal])
            projected_revenue = remaining_cycles * obs['market']['prices'].get(product_for[animal], 1)
            feed_cost = max(0, 29 - day) * obs['market']['prices'].get('WHEAT', 25)
            viable = projected_revenue > _ANIMAL_COST_NEW[animal] + feed_cost + 100
            if deficit > 0 and viable and bank >= _ANIMAL_COST_NEW[animal] + max(required, opening_reserve) and sum(stock.values()) < 95 and len(market) < 10:
                market.append(['BUY_ANIMAL', animal, 1]); bank -= _ANIMAL_COST_NEW[animal]
                stock[animal] = stock.get(animal, 0) + 1

    if step < 600 and len(farm['unlocked_quadrants']) < plan['land'][phase] and occupied >= 18 * len(farm['unlocked_quadrants']):
        land_cost = (1000, 2000, 4000)[min(2, len(farm['unlocked_quadrants']) - 1)]
        if bank >= land_cost + max(required, opening_reserve) and len(market) < 10:
            market.append(['BUY_LAND']); bank -= land_cost

    if hour < 8 and step < 704:
        hires_today = int(farm['hires_today'])
        for idx in range(hires_today, min(need_hands, len(next_hire_cost))):
            cost = next_hire_cost[idx]
            if bank < cost + feed_short * obs['market']['prices'].get('WHEAT', 25) or len(market) >= 10: break
            market.append(['HIRE']); bank -= cost
    return market


def candidate_agent(obs, configuration=None, plan=None):
    """Generate one complete action from public farm state and our private state."""
    plan = plan or _SELECTED_PLAN_NEW
    step = int(obs['step']); day = int(obs['day']); phase = _phase_new(day)
    seat = int(obs['player'])
    if step == 0 or step <= _SEASON_TARGETS_NEW.get(seat, {}).get('step', -1):
        _SEASON_TARGETS_NEW[seat] = {'step': -1, 'targets': {}}
    memory = _SEASON_TARGETS_NEW[seat]
    if step % 24 == 0:
        memory['targets'] = {}
    farm = obs['farms'][obs['player']]; private = obs['private']
    positions = [farm['farmer']] + list(farm['hands'])
    tiles = farm['tiles']; seeds = dict(private['seeds']); shed = dict(private['shed'])
    shops = obs['town'].get('unlocked_shops', ())
    crop_counts = {}; live = {a: 0 for a in _ANIMALS_NEW}; structures = {a: 0 for a in _ANIMALS_NEW}
    occupied = 0; tasks = []
    for y, row in enumerate(tiles):
        for x, tile in enumerate(row):
            if tile == 'LOCKED': continue
            if tile is not None: occupied += 1
            if not isinstance(tile, dict): continue
            kind = tile.get('kind')
            if kind == 'PLANT':
                item = tile['crop']; crop_counts[item] = crop_counts.get(item, 0) + 1
                age = day - int(tile['planted_day']); first, mature = _CROP_DAYS_NEW[item]
                is_ongoing = item in ('TOMATO', 'STRAWBERRY')
                if tile.get('yield_units', 0) > 0 and (age >= mature or (is_ongoing and age >= first) or step >= 705):
                    tasks.append((1, x, y, ['HARVEST']))
                elif not tile.get('watered_today') and (tile.get('consecutive_unwatered', 0) >= 1 or age >= (mature + 1) // 2):
                    tasks.append((2, x, y, ['WATER']))
                elif plan['fertilize'][phase] and item in ('MELON', 'STRAWBERRY') and age >= (mature + 1) // 2 and tile.get('fertilized_until_day', -1) < day:
                    tasks.append((4, x, y, ['FERTILIZE']))
            elif kind in ('COOP', 'PASTURE'):
                animal = tile.get('animal')
                if animal:
                    live[animal] += 1; structures[animal] += 1
                    if not tile.get('fed_today'):
                        tasks.append((0, x, y, ['FEED']))
                    if tile.get('yield_units', 0) > 0:
                        tasks.append((1, x, y, ['HARVEST']))
                    if plan['care'][phase] and tile.get('fed_today') and not tile.get('cared_today'):
                        tasks.append((3, x, y, ['CARE']))
                    if plan['fertilize'][phase] and tile.get('fertilizer_available'):
                        tasks.append((4, x, y, ['COLLECT_FERTILIZER']))
                else:
                    options = ('GOOSE',) if kind == 'COOP' else ('COW', 'SHEEP')
                    chosen = max(options, key=lambda a: (
                        int(shed.get(a, 0) > 0),
                        plan['animals'][phase][_ANIMALS_NEW.index(a)] - structures[a],
                        -_ANIMALS_NEW.index(a)))
                    structures[chosen] += 1
                    if shed.get(chosen, 0) > 0:
                        tasks.append((3, x, y, ['PLACE', chosen]))
            elif kind == 'WEED':
                tasks.append((6, x, y, ['DIG']))

    rival = {}
    for row in obs['farms'][1 - obs['player']]['tiles']:
        for tile in row:
            if isinstance(tile, dict):
                key = tile.get('crop') or tile.get('animal')
                if key: rival[key] = rival.get(key, 0) + 1
    crop = _choose_crop_new(plan, phase, crop_counts, shops, obs['market']['prices'], day, rival)
    open_cells = [(x, y) for y, row in enumerate(tiles) for x, tile in enumerate(row) if tile is None]
    crop_capacity = max(2, len(positions) * 3)
    if crop and seeds.get(crop, 0) > 0 and sum(crop_counts.values()) < crop_capacity:
        for x, y in open_cells: tasks.append((5, x, y, ['PLANT', crop]))
    for animal, target in zip(_ANIMALS_NEW, plan['animals'][phase]):
        if step >= 640: break
        need = max(0, target - structures[animal])
        if need:
            op = 'BUILD_COOP' if animal == 'GOOSE' else 'BUILD_PASTURE'
            for x, y in open_cells: tasks.append((4, x, y, [op, animal]))

    worker_actions = []; assigned = set(); planned_seed = dict(seeds)
    planned_shed = dict(shed); built = {a: 0 for a in _ANIMALS_NEW}
    for actor, pos in enumerate(positions):
        cargo = private['inventories'][actor] if actor < len(private['inventories']) else {}
        produce = sum(v for k, v in cargo.items() if k in _PRODUCTS_NEW and k != 'WHEAT')
        if produce >= plan['cargo_threshold'] or (produce and (obs['hour'] >= 20 or step >= 705)):
            cmd = ['DROP'] if _access_new(pos) else _move_new(pos, _nearest_access_new(pos))
            worker_actions.append(cmd); continue
        candidates = []
        for priority, x, y, cmd in tasks:
            if (x, y) in assigned: continue
            op = cmd[0]; item = cmd[1] if len(cmd) > 1 else None
            if op == 'PLANT' and planned_seed.get(item, 0) <= 0: continue
            if op.startswith('BUILD_') and structures[item] + built[item] >= plan['animals'][phase][_ANIMALS_NEW.index(item)]: continue
            if op == 'PLACE' and not (cargo.get(item, 0) or planned_shed.get(item, 0)): continue
            dist = abs(pos[0] - x) + abs(pos[1] - y)
            same_target = memory['targets'].get(actor) == (x, y)
            score = dist + 2 * priority - (8 if same_target else 0)
            candidates.append((score, priority, dist, y, x, cmd))
        if not candidates:
            worker_actions.append(['PASS']); continue
        _, priority, dist, y, x, cmd = min(candidates)
        op = cmd[0]; item = cmd[1] if len(cmd) > 1 else None
        if op == 'FEED' and not cargo.get('WHEAT', 0):
            if planned_shed.get('WHEAT', 0) > 0:
                if _access_new(pos):
                    qty = min(planned_shed['WHEAT'], 4)
                    worker_actions.append(['PICKUP', 'WHEAT', qty]); planned_shed['WHEAT'] -= qty
                else: worker_actions.append(_move_new(pos, _nearest_access_new(pos)))
            else: worker_actions.append(['PASS'])
            continue
        if op == 'FERTILIZE' and not cargo.get('FERTILIZER', 0):
            if planned_shed.get('FERTILIZER', 0) > 0:
                if _access_new(pos):
                    worker_actions.append(['PICKUP', 'FERTILIZER', 1]); planned_shed['FERTILIZER'] -= 1
                else: worker_actions.append(_move_new(pos, _nearest_access_new(pos)))
            else: worker_actions.append(['PASS'])
            continue
        if op == 'PLACE' and not cargo.get(item, 0):
            if _access_new(pos):
                worker_actions.append(['PICKUP', item, 1]); planned_shed[item] = planned_shed.get(item, 0) - 1
            else: worker_actions.append(_move_new(pos, _nearest_access_new(pos)))
            continue
        assigned.add((x, y))
        memory['targets'][actor] = (x, y)
        if dist:
            worker_actions.append(_move_new(pos, (x, y))); continue
        if op == 'PLANT': planned_seed[item] -= 1
        if op.startswith('BUILD_'): built[item] += 1
        worker_actions.append(cmd[:1] if op.startswith('BUILD_') else cmd)

    # Hires are effective next turn. Cap them to existing tasks and free tiles.
    useful_hands = min(plan['hands'][phase], max(0, len(tasks) // 3 + 1), 8)
    market = _market_new(obs, plan, phase, worker_actions, crop, occupied, live, useful_hands)
    if step == 0 and plan['opening_wash']:
        market = [['BUY_PRODUCT', 'WHEAT', 13], ['BUY_PRODUCT', 'WHEAT', 30],
                  ['SELL', 'WHEAT', 30]] + market[:7]
    memory['step'] = step
    return {'farmer': worker_actions[0], 'hands': worker_actions[1:], 'market': market[:10]}
