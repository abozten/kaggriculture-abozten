"""Sub45 public-opening-conditioned first-after-drain sale layer."""

# DEV_BASE_BRIDGE_BEGIN
from . import sub40c as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB40C_PARENT = agent
del agent

DEBUG = False

_SUB45_REPORT = {
    'lite_games': 0,
    'early_sale_orders': 0,
    'early_sale_units': 0,
    'milk_early_units': 0,
    'milk_early_rev': 0,
    'milk_min_marginal_p': 999999,
    'milk_early_rejected_units': 0,
}

_SUB45_OPENING = {}
_SUB45_EARLY_BASE = {
    'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
    'EGG': 50, 'MILK': 160, 'WOOL': 200,
}


def agent(observation, configuration=None):
    result = _SUB40C_PARENT(observation, configuration)
    step = int(observation['step'])
    seat = int(observation['player'])
    other_bank = float(observation['farms'][1 - seat]['money'])
    if step == 0:
        _SUB45_OPENING[seat] = {'start': other_bank, 'net_spend': None}
    elif step == 1 and seat in _SUB45_OPENING:
        _SUB45_OPENING[seat]['net_spend'] = round(_SUB45_OPENING[seat]['start'] - other_bank)
    if not 24 <= step < 700 or step % 4 != 1:
        return result
    net_spend = _SUB45_OPENING.get(seat, {}).get('net_spend')
    floor = 0.80 if net_spend == 133 else 0.30 if net_spend == 146 else 0.50
    orders = result.get('market', [])
    if len(orders) >= 10:
        return result
    planned = {order[1] for order in orders if len(order) >= 3 and order[0] == 'SELL'}
    shed = observation['private']['shed']
    prices = observation['market']['prices']
    for item, base_price in _SUB45_EARLY_BASE.items():
        if len(orders) >= 10:
            break
        qty = int(shed.get(item, 0))
        if qty <= 0 or item in planned:
            continue
        threshold = max(base_price * floor, 100 if item == 'MILK' else 0)
        if item == 'MILK':
            inv = int(observation['market']['inventory'].get(item, 10000))
            q_safe = 0
            sale_rev = 0
            min_p = 999999
            for q in range(1, qty + 1):
                p = _exact_market_price(item, inv)
                if p < threshold:
                    break
                q_safe = q
                sale_rev += p
                if p < min_p:
                    min_p = p
                if p > 1:
                    inv += 1
            if q_safe > 0:
                orders.append(['SELL', item, q_safe])
                _SUB45_REPORT['early_sale_orders'] += 1
                _SUB45_REPORT['early_sale_units'] += q_safe
                _SUB45_REPORT['milk_early_units'] += q_safe
                _SUB45_REPORT['milk_early_rev'] += sale_rev
                if min_p < _SUB45_REPORT['milk_min_marginal_p']:
                    _SUB45_REPORT['milk_min_marginal_p'] = min_p
                rejected = qty - q_safe
                if rejected > 0:
                    _SUB45_REPORT['milk_early_rejected_units'] += rejected
        elif prices[item] >= threshold:
            orders.append(['SELL', item, qty])
            _SUB45_REPORT['early_sale_orders'] += 1
            _SUB45_REPORT['early_sale_units'] += qty
    return result


agent.telemetry = _refresh_telemetry()
agent.telemetry["_SUB45_REPORT"] = _SUB45_REPORT
