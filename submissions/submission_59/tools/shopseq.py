"""Shop sequence of a seed under rg.py's CRN patch (shop = first draw of the day RNG)."""
import random
SHOPS = sorted(['BAKERY', 'PIZZA_SHOP', 'BRUNCH_SPOT', 'YARN_STORE', 'ICE_CREAM_SHOP', 'PET_CAFE', 'SMOOTHIE_SHOP', 'FARMERS_MARKET'])
def shops(seed, n=8):
    out = []
    for day in range(30):
        if (day + 1) % 3 == 0 and len(out) < n:
            out.append(random.Random((seed * 1_000_003) ^ day).choice(SHOPS))
    return out
