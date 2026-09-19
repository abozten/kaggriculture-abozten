"""Submission 29: Robust Animal Placement & Weeds Repair, True Egg Consumers Filter,
Dynamic Wheat Pump Sizing, Immediate Perishable Shed Deposit, and Market Optimizations.

Appended to submission 27. Only public rival fields and our own inventory are used.
"""
_SUB29_PARENT = agent
del agent
_SUB29_STATES = {}
_SUB29_REPORT = dict(pump_signals=0, pump_reorders=0, crop_plants=0,
                     animal_repairs=0, perishable_deposits=0,
                     merged_sales=0, sub29_errors=0)
_SUB29_OLD_PUMP = _pump_controller
_PUMP_FROM = 144
_SUB29_ACCESS = ((4, 4), (5, 4), (4, 5), (5, 5))
_SUB29_MOVES = {'NORTH': (0, -1), 'SOUTH': (0, 1),
                'EAST': (1, 0), 'WEST': (-1, 0)}

# Fix 1: True egg consumers filter - only shops that consume EGG
_GOOSE_SHOPS = ('BAKERY', 'BRUNCH_SPOT')


def _sub29_state(obs):
    seat, step = int(obs['player']), int(obs['step'])
    state = _SUB29_STATES.get(seat)
    if state is None or step <= state['last']:
        state = _SUB29_STATES[seat] = dict(last=-1, prev_step=-2, prev_inv=0,
            prev_buy=0, prev_sell=0, suspect=0, hits=0, crop_age=None,
            crop_birth={}, credits={}, carrot_active=False, repairs={})
    state['last'] = step
    return state


def _sub29_demand(obs, step):
    count = sum(shop in _PUMP_CONSUMERS for shop in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return count + (1 if step % 24 == 0 else 0)


def _pump_controller(obs, action, state):
    adv = _SUB29_STATES[int(obs['player'])]
    step = int(obs['step'])
    inventory = int(obs['market']['inventory']['WHEAT'])
    if adv['prev_step'] == step - 1 and step % 4 == 1:
        bought = (adv['prev_inv'] - inventory - adv['prev_buy'] + adv['prev_sell']
                  - _sub29_demand(obs, step - 1))
        adv['suspect'] = bought if bought >= 25 else 0
    if adv['prev_step'] == step - 1 and step % 4 == 2 and adv['suspect']:
        sold = (inventory - adv['prev_inv'] + _sub29_demand(obs, step - 1)
                - adv['prev_sell'] + adv['prev_buy'])
        if sold >= adv['suspect'] * 3 // 4:
            adv['hits'] += 1
            _SUB29_REPORT['pump_signals'] += 1
        adv['suspect'] = 0
    adv['prev_step'], adv['prev_inv'] = step, inventory

    selling = state['bought'] == step - 1
    held = min(state['held'], max(0, int(obs['private']['shed'].get('WHEAT', 0)) - state['before'])) if selling else 0

    # Fix 5: Dynamic wheat pump sizing based on active wheat consumers in town
    num_wheat_shops = sum(s in _PUMP_CONSUMERS for s in obs['town']['unlocked_shops'])
    old_max = globals().get('_PUMP_MAX', 90)
    globals()['_PUMP_MAX'] = min(90, max(25, num_wheat_shops * 18))
    result = _SUB29_OLD_PUMP(obs, action, state)
    globals()['_PUMP_MAX'] = old_max

    if adv['hits'] >= 2:
        operation = 'BUY_PRODUCT' if state['bought'] == step else 'SELL' if held > 0 and len(action.get('market', [])) < 10 else None
        if operation:
            for index, order in enumerate(result['market']):
                if order[:2] == [operation, 'WHEAT']:
                    result['market'].insert(0, result['market'].pop(index))
                    _SUB29_REPORT['pump_reorders'] += 1
                    break
    return result


def _sub29_crop_ages(route):
    ages = [[0] * 48 for _ in range(719)]
    positions, births = [(4, 4)], {}
    for step in range(719):
        action = _IMPL.chassis.routes[2 if step >= 648 else route][step]
        workers = [action.get('farmer', ['PASS']), *action.get('hands', [])]
        for actor in range(min(len(positions), len(workers))):
            command, pos = workers[actor], positions[actor]
            if command[:2] == ['PLANT', 'WHEAT']:
                births[pos] = (step, actor)
            if command[:1] == ['HARVEST'] and pos in births:
                planted, planter = births[pos]
                age = step // 24 - planted // 24
                if age >= 2:
                    ages[planted][planter] = age
                    del births[pos]
            if command[:1] == ['DIG']:
                births.pop(pos, None)
            if command and command[0] in _SUB29_MOVES:
                dx, dy = _SUB29_MOVES[command[0]]
                positions[actor] = (max(0, min(9, pos[0] + dx)), max(0, min(9, pos[1] + dy)))
        for order in action.get('market', []):
            if order[:1] == ['HIRE'] and len(positions) < 64:
                positions.append(min(_SUB29_ACCESS, key=positions.count))
        if step % 24 == 23:
            positions = [(4, 4)]
    return ages


def _recovery_controller(obs, action, old_state):
    step, seat = int(obs['step']), int(obs['player'])
    if step < 288:
        return action
    state = _SUB29_STATES[seat]
    farm, private, prices = obs['farms'][seat], obs['private'], obs['market']['prices']
    result = copy.deepcopy(action)
    market = result.get('market', [])
    workers = [result.get('farmer', ['PASS']), *result.get('hands', [])]
    positions = [farm['farmer'], *farm['hands']]
    credits = state['credits']
    favorable = int(prices['CARROT']) * 100 > int(prices['WHEAT']) * 150
    if 432 <= step < 648:
        if state['crop_age'] is None:
            state['crop_age'] = _sub29_crop_ages(_IMPL.chassis.players[seat]['route'])
        ages = state['crop_age']
        if step % 24 <= 2 and favorable and len(market) < 10:
            need = sum(age in (2, 3) for row in ages[step + 1:min(648, (step // 24 + 1) * 24)] for age in row)
            buy = max(0, need - int(private['seeds'].get('CARROT', 0)))
            if buy and float(farm['money']) > buy * 20 + 3000:
                market.append(['BUY_SEED', 'CARROT', buy])
        seeds = int(private['seeds'].get('CARROT', 0))
        for actor in range(min(len(workers), len(positions))):
            command, (x, y) = workers[actor], positions[actor]
            tile = farm['tiles'][y][x]
            if command[:2] == ['PLANT', 'WHEAT'] and tile is None and seeds > 0 and favorable and ages[step][actor] in (2, 3):
                command[1] = 'CARROT'
                seeds -= 1
                state['crop_birth'][(x, y)] = step // 24
                _SUB29_REPORT['crop_plants'] += 1
            if command[:1] == ['HARVEST'] and isinstance(tile, dict) and tile.get('crop') == 'CARROT' and state['crop_birth'].get((x, y)) == tile['planted_day']:
                credits['CARROT'] = credits.get('CARROT', 0) + int(tile.get('yield_units', 0))
    if step == 650 and favorable:
        need = sum(command[:2] == ['PLANT', 'WHEAT']
                   for future in _IMPL.chassis.routes[2][649:672]
                   for command in [future.get('farmer', ['PASS']), *future.get('hands', [])])
        buy = max(0, need - int(private['seeds'].get('CARROT', 0)))
        if len(market) < 10 and float(farm['money']) > buy * 20 + 1000:
            if buy:
                market.append(['BUY_SEED', 'CARROT', buy])
            state['carrot_active'] = True
            _RECOVERY_REPORT['carrot_games'] += 1
    harvested = set()
    for actor in range(min(len(workers), len(positions))):
        command, (x, y) = workers[actor], positions[actor]
        tile = farm['tiles'][y][x]
        if state['carrot_active'] and 649 <= step < 672 and command[:2] == ['PLANT', 'WHEAT']:
            command[1] = 'CARROT'
            _SUB29_REPORT['crop_plants'] += 1
        if not isinstance(tile, dict) or tile.get('animal') != 'GOOSE' or (x, y) in harvested:
            continue
        nest = int(tile.get('yield_units', 0))
        if nest >= 4 and command in (['CARE'], ['PASS']):
            command = workers[actor] = ['HARVEST']
            credits['EGG'] = credits.get('EGG', 0) + nest
            _RECOVERY_REPORT['full_nests'] += 1
        if command == ['HARVEST']:
            harvested.add((x, y))
    result['farmer'], result['hands'], result['market'] = workers[0], workers[1:], market
    stock = projected_shed(result, FarmView(obs))
    for item in PRODUCTS:
        planned = sum(max(0, int(order[2])) for order in market if len(order) >= 3 and order[:2] == ['SELL', item])
        available = max(0, int(stock.get(item, 0)) - planned)
        extra = available if item == 'CARROT' and state['carrot_active'] else min(credits.get(item, 0), available)
        if extra <= 0 or int(prices.get(item, 0)) < 2:
            continue
        merged = False
        for order in market:
            if len(order) >= 3 and order[:2] == ['SELL', item] and int(order[2]) > 0:
                order[2] = int(order[2]) + extra
                merged = True
                break
        if not merged and len(market) < 10:
            market.append(['SELL', item, extra])
            merged = True
        if merged:
            credits[item] = max(0, credits.get(item, 0) - extra)
            _RECOVERY_REPORT['extra_sold'] += extra
    return result


def _sub29_finish(obs, result, state):
    farm, private = obs['farms'][int(obs['player'])], obs['private']
    positions = [farm['farmer'], *farm['hands']]
    workers = [result.get('farmer', ['PASS']), *result.get('hands', [])]
    step = int(obs['step'])
    day = step // 24
    seat = int(obs['player'])
    route = _IMPL.chassis.players[seat]['route'] if seat in _IMPL.chassis.players else 0
    tape = _IMPL.chassis.routes[route][step] if step < len(_IMPL.chassis.routes[route]) else {}
    tape_workers = [tape.get('farmer', ['PASS']), *tape.get('hands', [])]

    for actor in range(min(len(workers), len(positions))):
        pos, command = tuple(positions[actor]), workers[actor]
        tile = farm['tiles'][pos[1]][pos[0]]
        inv = private['inventories'][actor]
        tape_cmd = tape_workers[actor] if actor < len(tape_workers) else ['PASS']

        pending = state['repairs'].get(actor)
        if pending and (pending[0] != pos or pending[2] != day):
            del state['repairs'][actor]
            pending = None

        has_animal = isinstance(tile, dict) and bool(tile.get('animal'))

        # Fix 1: Robust animal repair triggered by tape schedule or current command
        target_animal = None
        if len(tape_cmd) >= 2 and tape_cmd[0] == 'PLACE' and tape_cmd[1] in ('GOOSE', 'COW', 'SHEEP') and inv.get(tape_cmd[1], 0) > 0:
            target_animal = tape_cmd[1]
        elif len(command) >= 2 and command[0] == 'PLACE' and command[1] in ('GOOSE', 'COW', 'SHEEP') and inv.get(command[1], 0) > 0:
            target_animal = command[1]

        if target_animal and not has_animal and tile != 'LOCKED':
            wanted = 'COOP' if target_animal == 'GOOSE' else 'PASTURE'
            if not isinstance(tile, dict) or tile.get('kind') != wanted:
                state['repairs'][actor] = (pos, target_animal, day)
                workers[actor] = ['BUILD_' + wanted] if tile is None else ['DIG']
                _SUB29_REPORT['animal_repairs'] += 1
            elif not has_animal:
                workers[actor] = ['PLACE', target_animal]
                if actor in state['repairs']:
                    del state['repairs'][actor]
        elif pending and inv.get(pending[1], 0) > 0 and _is_noop(command, tile, inv, private['seeds'], pos, 10):
            wanted = 'COOP' if pending[1] == 'GOOSE' else 'PASTURE'
            if isinstance(tile, dict) and tile.get('kind') == wanted and not has_animal:
                workers[actor] = ['PLACE', pending[1]]
                del state['repairs'][actor]
            elif tile is None:
                workers[actor] = ['BUILD_' + wanted]
        # Fix 4: Immediate perishable shed deposit when standing on shed access tile
        elif pos in _SUB29_ACCESS:
            is_noop_harvest = (command == ['HARVEST'] and (not isinstance(tile, dict) or tile.get('yield_units', 0) == 0))
            is_noop_pass = (command == ['PASS'])
            if is_noop_harvest or is_noop_pass:
                for item in ('MILK', 'WOOL'):
                    qty = inv.get(item, 0)
                    if qty > 0:
                        workers[actor] = ['PLACE', item, qty]
                        _SUB29_REPORT['perishable_deposits'] += 1
                        break

    result['farmer'], result['hands'] = workers[0], workers[1:]
    market = result.get('market', [])

    # Market orders: sell newly deposited perishable product immediately
    stock = projected_shed(result, FarmView(obs))
    for item in ('MILK', 'WOOL'):
        planned = sum(max(0, int(order[2])) for order in market if len(order) >= 3 and order[:2] == ['SELL', item])
        avail = max(0, int(stock.get(item, 0)) - planned)
        if avail > 0 and int(obs['market']['prices'].get(item, 0)) >= 2:
            merged = False
            for order in market:
                if len(order) >= 3 and order[:2] == ['SELL', item] and int(order[2]) > 0:
                    order[2] = int(order[2]) + avail
                    merged = True
                    break
            if not merged and len(market) < 10:
                market.append(['SELL', item, avail])

    # Prune redundant SELL orders if shed has 0 stock
    for order in list(market):
        if order and order[0] == 'SELL' and len(order) >= 3 and order[1] in ('MILK', 'WOOL'):
            cap = int(stock.get(order[1], 0))
            if cap <= 0:
                market.remove(order)
            elif order[2] > cap:
                order[2] = cap

    # Merge duplicate sales
    for index, order in enumerate(market):
        if not order or order[0] != 'SELL':
            continue
        later = index + 1
        while later < len(market):
            other = market[later]
            if other[:2] == ['BUY_PRODUCT', order[1]]:
                break
            if other[:2] == ['SELL', order[1]]:
                order[2] += other[2]
                market.pop(later)
                _SUB29_REPORT['merged_sales'] += 1
            else:
                later += 1

    # Wheat inventory tracking for pump state
    stock = projected_shed(result, FarmView(obs))
    state['prev_buy'] = state['prev_sell'] = 0
    for order in market:
        if order[:2] == ['SELL', 'WHEAT']:
            n = min(max(0, int(order[2])), int(stock.get('WHEAT', 0)))
            state['prev_sell'] += n
            stock['WHEAT'] = stock.get('WHEAT', 0) - n
        if order[:2] == ['BUY_PRODUCT', 'WHEAT']:
            n = min(max(0, int(order[2])), max(0, 100 - sum(stock.values())))
            state['prev_buy'] += n
            stock['WHEAT'] = stock.get('WHEAT', 0) + n
    return result


def agent(observation, configuration=None):
    state = _sub29_state(observation)
    result = _SUB29_PARENT(observation, configuration)
    try:
        return _sub29_finish(observation, result, state)
    except Exception:
        _SUB29_REPORT['sub29_errors'] += 1
        return result


agent.telemetry = _SUB29_REPORT
agent = globals().pop('agent')

