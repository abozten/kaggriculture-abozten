from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def build_refined_sub31(name='cand_refined'):
    base_src = (ROOT / 'submissions' / 'other_v94' / 'main.py').read_text(encoding='utf-8')
    
    extension = '''

# ===========================================================================
# SUBMISSION 31: Merging our methods with the 2945 v9/4 chassis
# ===========================================================================
_SUB31_PARENT = agent
del agent

_PUMP_FROM, _PUMP_TO, _PUMP_MAX, _PUMP_ROOM, _PUMP_CASH = 360, 710, 90, 10, 3000
_PUMP_CONSUMERS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP')
_PUMP_STATES = {}
_SUB31_STATES = {}
_SUB31_ACCESS = ((4, 4), (5, 4), (4, 5), (5, 5))

_SUB31_REPORT = {
    'pump_buys': 0, 'pump_units': 0, 'pump_skips': 0,
    'animal_repairs': 0, 'perishable_deposits': 0,
    'merged_sales': 0, 'seed_shortfalls': 0, 'sub31_errors': 0
}

def _sub31_state(obs):
    seat = int(obs['player'])
    step = int(obs['step'])
    st = _SUB31_STATES.get(seat)
    if st is None or step <= st['last']:
        st = _SUB31_STATES[seat] = {
            'last': -1, 'prev_step': -2, 'prev_inv': 0,
            'prev_buy': 0, 'prev_sell': 0, 'suspect': 0, 'hits': 0,
            'repairs': {}
        }
    st['last'] = step
    return st

def _sub31_demand(obs, step):
    count = sum(shop in _PUMP_CONSUMERS for shop in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return count + (1 if step % 24 == 0 else 0)

def _sub31_pump(obs, action, adv):
    step = int(obs['step'])
    seat = int(obs['player'])
    shed = obs['private'].get('shed', {}) or {}
    inventory = int(obs['market']['inventory']['WHEAT'])
    
    # Rival pump tracking: detect if opponent is also pumping wheat
    if adv['prev_step'] == step - 1 and step % 4 == 1:
        bought = (adv['prev_inv'] - inventory - adv['prev_buy'] + adv['prev_sell']
                  - _sub31_demand(obs, step - 1))
        adv['suspect'] = bought if bought >= 25 else 0
    if adv['prev_step'] == step - 1 and step % 4 == 2 and adv['suspect']:
        sold = (inventory - adv['prev_inv'] + _sub31_demand(obs, step - 1)
                - adv['prev_sell'] + adv['prev_buy'])
        if sold >= adv['suspect'] * 3 // 4:
            adv['hits'] += 1
        adv['suspect'] = 0
    adv['prev_step'], adv['prev_inv'] = step, inventory
    
    result = dict(action)
    market = [list(o) for o in (action.get('market') or [])]
    
    S = _PUMP_STATES.get(seat)
    if S is None or step <= S['last']:
        S = _PUMP_STATES[seat] = {'last': -1, 'held': 0, 'bought': -1, 'before': 0}
    S['last'] = step
    
    # Sell wheat bought in the previous step
    if S['bought'] == step - 1:
        got = max(0, int(shed.get('WHEAT', 0)) - S['before'])
        S['held'] = min(S['held'], got)
        S['bought'] = -1
        if S['held'] > 0 and len(market) < 10:
            merged = False
            for o in market:
                if len(o) >= 3 and o[0] == 'SELL' and o[1] == 'WHEAT' and 0 < int(o[2]) < 1000:
                    o[2] = int(o[2]) + S['held']
                    merged = True
                    break
            if not merged:
                # If rival also pumps and we are seat 0, put sell at front to front-run
                if adv['hits'] >= 1 and seat == 0:
                    market.insert(0, ['SELL', 'WHEAT', S['held']])
                else:
                    market.append(['SELL', 'WHEAT', S['held']])
        S['held'] = 0
    result['market'] = market
    
    if step < _PUMP_FROM or step > _PUMP_TO or step % 4 != 0:
        return result
    if not any(s in _PUMP_CONSUMERS for s in obs['town']['unlocked_shops']) or len(market) >= 10:
        return result
        
    # If rival is also pumping and we are in seat 1 (disadvantaged second order), skip pumping
    if adv['hits'] >= 1 and seat == 1:
        _SUB31_REPORT['pump_skips'] += 1
        return result
        
    for o in market:
        if len(o) >= 3 and o[1] == 'WHEAT' and o[0] in ('SELL', 'BUY_PRODUCT'):
            return result
            
    view = FarmView(obs)
    stock = projected_shed(result, view)
    room = 100 - sum(stock.values()) - _PUMP_ROOM
    price = int(obs['market']['prices'].get('WHEAT', 0)) + 3
    cash = int((float(obs['farms'][seat]['money']) - _PUMP_CASH) / max(1, price))
    
    num_wheat_shops = sum(s in _PUMP_CONSUMERS for s in obs['town']['unlocked_shops'])
    pump_cap = min(_PUMP_MAX, max(25, num_wheat_shops * 18))
    n = min(pump_cap, room, cash)
    if n <= 0:
        return result
        
    if adv['hits'] >= 1 and seat == 0:
        market.insert(0, ['BUY_PRODUCT', 'WHEAT', n])
    else:
        market.append(['BUY_PRODUCT', 'WHEAT', n])
        
    S['held'] = n
    S['bought'] = step
    S['before'] = int(shed.get('WHEAT', 0))
    _SUB31_REPORT['pump_buys'] += 1
    _SUB31_REPORT['pump_units'] += n
    result['market'] = market
    return result

def _sub31_controller(obs, action, state):
    result = dict(action)
    step = int(obs['step'])
    day = step // 24
    seat = int(obs['player'])
    farm = obs['farms'][seat]
    private = obs['private']
    
    # 1. Animal placement repair and accelerated deposits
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
        pending = state['repairs'].get(actor)
        if pending and (pending[0] != pos or pending[2] != day):
            del state['repairs'][actor]
            pending = None
            
        has_animal = isinstance(tile, dict) and bool(tile.get('animal'))
        target_animal = None
        if len(command) >= 2 and command[0] == 'PLACE' and command[1] in ('GOOSE', 'COW', 'SHEEP') and inv.get(command[1], 0) > 0:
            target_animal = command[1]
            
        if target_animal and not has_animal and tile != 'LOCKED':
            wanted = 'COOP' if target_animal == 'GOOSE' else 'PASTURE'
            if not isinstance(tile, dict) or tile.get('kind') != wanted:
                state['repairs'][actor] = (pos, target_animal, day)
                workers[actor] = ['BUILD_' + wanted] if tile is None else ['DIG']
                _SUB31_REPORT['animal_repairs'] += 1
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
                
        # Accelerated deposits on idle pass/noop near shed
        if pos in _SUB31_ACCESS:
            is_noop = _is_noop(command, tile, inv, private['seeds'], pos, 10)
            if is_noop:
                for item in sorted(('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG', 'CARROT', 'TOMATO'),
                                   key=lambda k: -inv.get(k, 0) * obs['market']['prices'].get(k, 0)):
                    qty = inv.get(item, 0)
                    if qty > 0:
                        workers[actor] = ['PLACE', item, qty]
                        accelerated[item] = accelerated.get(item, 0) + qty
                        _SUB31_REPORT['perishable_deposits'] += 1
                        break

    result['farmer'], result['hands'] = workers[0], workers[1:]
    market = [list(o) for o in (result.get('market') or [])]
    
    # 2. Market optimization: sell newly deposited goods immediately
    if accelerated:
        stock = projected_shed(result, FarmView(obs))
        prices = obs['market']['prices']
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
                        
    # 3. Prune redundant SELL orders if shed has 0 stock
    stock = projected_shed(result, FarmView(obs))
    for order in list(market):
        if order and order[0] == 'SELL' and len(order) >= 3 and order[1] in ('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG'):
            cap = int(stock.get(order[1], 0))
            if cap <= 0:
                market.remove(order)
            elif int(order[2]) > cap:
                order[2] = cap
                
    # 4. Merge duplicate sales
    for index, order in enumerate(market):
        if not order or order[0] != 'SELL' or len(order) < 3:
            continue
        later = index + 1
        while later < len(market):
            other = market[later]
            if other and len(other) >= 2 and other[:2] == ['BUY_PRODUCT', order[1]]:
                break
            if other and len(other) >= 3 and other[:2] == ['SELL', order[1]]:
                order[2] = int(order[2]) + int(other[2])
                market.pop(later)
                _SUB31_REPORT['merged_sales'] += 1
            else:
                later += 1
                
    result['market'] = market[:10]
    
    # 5. Wheat pump with rival detection & priority ordering
    result = _sub31_pump(obs, result, state)
    
    # Track wheat order volumes for pump state
    stock = projected_shed(result, FarmView(obs))
    state['prev_buy'] = state['prev_sell'] = 0
    for order in result.get('market', []):
        if len(order) >= 3 and order[:2] == ['SELL', 'WHEAT']:
            n = min(max(0, int(order[2])), int(stock.get('WHEAT', 0)))
            state['prev_sell'] += n
            stock['WHEAT'] = stock.get('WHEAT', 0) - n
        if len(order) >= 3 and order[:2] == ['BUY_PRODUCT', 'WHEAT']:
            n = min(max(0, int(order[2])), max(0, 100 - sum(stock.values())))
            state['prev_buy'] += n
            stock['WHEAT'] = stock.get('WHEAT', 0) + n
            
    # 6. Seed feasibility guard
    seeds = dict(private['seeds'])
    all_workers = [result.get('farmer', ['PASS']), *result.get('hands', [])]
    short = False
    for actor, cmd in enumerate(all_workers):
        if cmd[:1] != ['PLANT'] or len(cmd) < 2:
            continue
        crop = cmd[1]
        if seeds.get(crop, 0) > 0:
            seeds[crop] -= 1
        else:
            all_workers[actor] = ['PASS']
            short = True
    if short:
        _SUB31_REPORT['seed_shortfalls'] += 1
    result['farmer'], result['hands'] = all_workers[0], all_workers[1:]
    
    return result

def agent(observation, configuration=None):
    state = _sub31_state(observation)
    result = _SUB31_PARENT(observation, configuration)
    try:
        return _sub31_controller(observation, result, state)
    except Exception:
        _SUB31_REPORT['sub31_errors'] += 1
        return result

agent.telemetry = _SUB31_REPORT
agent = globals().pop('agent')
'''

    full_code = base_src + extension
    dest = ROOT / 'submissions' / name
    dest.mkdir(exist_ok=True, parents=True)
    (dest / 'main.py').write_text(full_code, encoding='utf-8')
    return dest / 'main.py'

if __name__ == '__main__':
    cand_path = build_refined_sub31('cand_refined')
    print('Refined candidate built at:', cand_path)

