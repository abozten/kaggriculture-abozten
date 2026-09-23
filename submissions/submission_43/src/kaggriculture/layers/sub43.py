"""Sub43 first-after-drain inventory sale layer over frozen Sub42."""

# DEV_BASE_BRIDGE_BEGIN
from . import sub40c as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB40C_PARENT = agent
del agent

DEBUG = False

_SUB42_REPORT = {
    'lite_games': 0,
    'early_sale_orders': 0,
    'early_sale_units': 0,
}

_SUB43_EARLY_BASE = {
    'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
    'EGG': 50, 'MILK': 160, 'WOOL': 200,
}


def agent(observation, configuration=None):
    result = _SUB40C_PARENT(observation, configuration)
    step = int(observation['step'])
    if not 24 <= step < 700 or step % 4 != 1:
        return result
    orders = result.get('market', [])
    if len(orders) >= 10:
        return result
    planned = {order[1] for order in orders if len(order) >= 3 and order[0] == 'SELL'}
    shed = observation['private']['shed']
    prices = observation['market']['prices']
    for item, base_price in _SUB43_EARLY_BASE.items():
        if len(orders) >= 10:
            break
        qty = int(shed.get(item, 0))
        if qty > 0 and item not in planned and prices[item] >= base_price * 0.50:
            orders.append(['SELL', item, qty])
            _SUB42_REPORT['early_sale_orders'] += 1
            _SUB42_REPORT['early_sale_units'] += qty
    return result


agent.telemetry = _refresh_telemetry()
agent.telemetry["_SUB42_REPORT"] = _SUB42_REPORT
