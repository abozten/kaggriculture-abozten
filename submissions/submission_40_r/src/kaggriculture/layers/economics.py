"""Submission 40 current layer: economics."""
from .bootstrap import _EXACT_MARKET_PARAMS, _EXACT_SHOPS, _EXACT_TOWN_CENTER_PRODUCTS, math

# KAGGLE_BODY_START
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


def _exact_buy_cost(item, inventory, qty, params=None):
    """A BUY_PRODUCT unit is quoted at its post-buy inventory."""
    inv = int(inventory)
    cost = 0
    for _ in range(max(0, int(qty))):
        inv -= 1
        cost += _exact_market_price(item, inv, params)
    return cost, inv


def _exact_buy_fill(item, inventory, requested, cash, room, params=None):
    """Return the units an ordered market purchase can actually execute."""
    inv = int(inventory)
    spent = 0
    filled = 0
    for _ in range(max(0, min(int(requested), int(room)))):
        price = _exact_market_price(item, inv - 1, params)
        if spent + price > cash:
            break
        spent += price
        inv -= 1
        filled += 1
    return spent, inv, filled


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


