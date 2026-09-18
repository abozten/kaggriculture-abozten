# Appended to submission 26 by build_recovery.py. Uses the existing FarmView,
# projected_shed and chassis helpers; the resulting main.py is self-contained.
_RECOVERY_PARENT = agent
del agent
_RECOVERY_STATES = {}
_RECOVERY_REPORT = {'full_nests': 0, 'carrot_games': 0, 'carrot_plants': 0,
                    'extra_sold': 0, 'recovery_errors': 0}


def _recovery_controller(obs, action, state):
    step = int(obs['step'])
    if step < 288:
        return action
    seat = int(obs['player'])
    farm = obs['farms'][seat]
    private = obs['private']
    prices = obs['market']['prices']
    result = copy.deepcopy(action)
    market = result.get('market', [])

    # The terminal route plants wheat on day 27 and harvests on day 29.
    # Carrots mature on the same schedule. Buy their seeds before the workers
    # arrive, retaining the established movement/watering/harvesting schedule.
    if step == 650 and int(prices['CARROT']) * 100 > int(prices['WHEAT']) * 150:
        need = 0
        for future in _IMPL.chassis.routes[2][649:672]:
            for work in [future.get('farmer', ['PASS']), *future.get('hands', [])]:
                if work[:2] == ['PLANT', 'WHEAT']:
                    need += 1
        buy = max(0, need - int(private.get('seeds', {}).get('CARROT', 0)))
        if len(market) < 10 and float(farm['money']) > buy * 20 + 1000:
            if buy:
                market.append(['BUY_SEED', 'CARROT', buy])
            state['carrot_active'] = True
            _RECOVERY_REPORT['carrot_games'] += 1

    workers = [result.get('farmer', ['PASS']), *result.get('hands', [])]
    positions = [farm['farmer'], *farm.get('hands', [])]
    harvested = set()
    for actor in range(min(len(workers), len(positions))):
        work = workers[actor]
        x, y = positions[actor]
        tile = farm['tiles'][y][x]
        if state['carrot_active'] and 649 <= step < 672 and work[:2] == ['PLANT', 'WHEAT']:
            work[1] = 'CARROT'
            _RECOVERY_REPORT['carrot_plants'] += 1
        if not isinstance(tile, dict) or tile.get('animal') != 'GOOSE' or (x, y) in harvested:
            continue
        nest = int(tile.get('yield_units', 0))
        if nest >= 4 and work in (['CARE'], ['PASS']):
            workers[actor] = work = ['HARVEST']
            state['credit'] += nest
            _RECOVERY_REPORT['full_nests'] += 1
        if work == ['HARVEST']:
            harvested.add((x, y))
    result['farmer'], result['hands'] = workers[0], workers[1:]
    result['market'] = market

    stock = projected_shed(result, FarmView(obs))
    for item in ('CARROT', 'EGG'):
        planned = sum(max(0, int(order[2])) for order in market
                      if len(order) >= 3 and order[:2] == ['SELL', item])
        available = max(0, int(stock.get(item, 0)) - planned)
        extra = available if item == 'CARROT' and state['carrot_active'] else (
            min(state['credit'], available) if item == 'EGG' else 0)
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
            if item == 'EGG':
                state['credit'] = max(0, state['credit'] - extra)
            _RECOVERY_REPORT['extra_sold'] += extra
    return result


def agent(observation, configuration=None):
    result = _RECOVERY_PARENT(observation, configuration)
    try:
        step, seat = int(observation['step']), int(observation['player'])
        state = _RECOVERY_STATES.get(seat)
        if state is None or step <= state['last']:
            state = _RECOVERY_STATES[seat] = {'last': -1, 'credit': 0, 'carrot_active': False}
        state['last'] = step
        return _recovery_controller(observation, result, state)
    except Exception:
        _RECOVERY_REPORT['recovery_errors'] += 1
        return result


agent.telemetry = _RECOVERY_REPORT
agent = globals().pop('agent')
