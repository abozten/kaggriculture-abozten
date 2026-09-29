"""Sub 67 DSM clone: observation encoder and action vocabulary, shared by dump.py, train.py and the agent.

encode(obs) -> grid int8 [NCH, 10, 10], glob float32 [NG], units int16 [n_units, NU]
The model embeds/scales these itself, so this file is the only place features are defined.
Pure python + numpy (the agent imports it on Kaggle).
"""
import numpy as np

CROPS = ['WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON']
FIRST = {'WHEAT': 2, 'CARROT': 2, 'TOMATO': 8, 'STRAWBERRY': 10, 'MELON': 10, 'GOOSE': 4, 'COW': 8, 'SHEEP': 6}
MAXD = {'WHEAT': 4, 'CARROT': 3, 'MELON': 12}
ANIMALS = ['GOOSE', 'COW', 'SHEEP']
PRODUCTS = ['WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER']
ITEMS = PRODUCTS + ANIMALS
BASE = {'WHEAT': 25, 'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250, 'EGG': 50, 'MILK': 160, 'WOOL': 200,
        'FERTILIZER': 100}
SHOPS = ['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP',
         'YARN_STORE']
QUADS = ['NW', 'NE', 'SW', 'SE']
SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
PERIOD = {'TOMATO': 1, 'STRAWBERRY': 2, 'GOOSE': 1, 'COW': 2, 'SHEEP': 3}
MAX_UNITS = 16
N_STYLE = 32           # style slot: v1-v3 = DSM submission (16 slots), v4+ = top-team leaderboard rank
N_STYLE = int(__import__('os').environ.get('S67_NSTYLE', N_STYLE))   # dump.py of v2-layout data: S67_NSTYLE=16

# tile classes
CLS = ['LOCKED', 'EMPTY', 'WEED'] + CROPS + ['COOP', 'PASTURE'] + ANIMALS
CI = {c: i for i, c in enumerate(CLS)}
NCLS = len(CLS)
# int grid channels
CH = ['cls', 'age', 'yield', 'done', 'miss', 'boost', 'left', 'care', 'ripe', 'wait', 'units', 'shed', 'ocls', 'window']
NCH = len(CH)

# unit int features: idx, x, y, inventory of ITEMS
NU = 3 + len(ITEMS)


def tile_ints(t, day):
    """(cls, age, yield, done, miss, boost, left, care, ripe, wait, window)"""
    if t is None:
        return CI['EMPTY'], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    if t == 'LOCKED':
        return CI['LOCKED'], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    k = t.get('kind')
    if k == 'WEED':
        return CI['WEED'], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    if k == 'PLANT':
        c = t['crop']
        age = day - t['planted_day']
        y = t.get('yield_units', 0)
        fu = t.get('fertilized_until_day', -1)
        ripe = int(y > 0 and age >= FIRST[c])
        win = 0
        if c in MAXD:
            win = int((MAXD[c] + 1) // 2 <= age <= MAXD[c])
        return (CI[c], min(age, 31), min(y, 15), int(bool(t.get('watered_today'))), min(t.get('consecutive_unwatered', 0), 3),
                int(fu >= day), max(0, min(fu - day + 1, 3)), 0, ripe, max(0, min(FIRST[c] - age, 15)), win)
    a = t.get('animal')
    if a is None:
        return CI[k], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    age = day - t['placed_day']
    y = t.get('yield_units', 0)
    return (CI[a], min(age, 31), min(y, 15), int(bool(t.get('fed_today'))), min(t.get('consecutive_unfed', 0), 3),
            int(bool(t.get('cared_today'))), int(bool(t.get('fertilizer_available'))), min(t.get('pending_care_bonus', 0), 15),
            int(y > 0), max(0, min(FIRST[a] - age, 15)), 0)


def _g(d, k, default=0):
    try:
        v = d.get(k, default)
    except AttributeError:
        v = default
    return default if v is None else v


EXTRA = 1          # v2+: per-item goods carried (all units / units at the shed); v1 models use EXTRA = 0
OPP_DETAIL = int(__import__('os').environ.get('S67_OPP_DETAIL', '0'))  # experimental; old builds stay byte-for-byte compatible
NG0 = 24 + 30 + 6 + 4 + 3 + 2 * len(ITEMS) + len(CROPS) + 2 * len(PRODUCTS) + len(SHOPS) + 3 + 3 + N_STYLE
NG = NG0 + (2 * len(ITEMS) if EXTRA else 0) + (3 * len(PRODUCTS) if OPP_DETAIL else 0)


def encode(obs, style=0):
    me = int(obs['player'])
    step = int(obs.get('step', 0) or 0)
    day, hour = int(obs['day']), int(obs['hour'])
    farm, opp = obs['farms'][me], obs['farms'][1 - me]
    pv = obs['private']
    grid = np.zeros((NCH, 10, 10), np.int8)
    opp_counts = np.zeros(len(PRODUCTS), np.float32) if OPP_DETAIL else None
    opp_held = np.zeros(len(PRODUCTS), np.float32) if OPP_DETAIL else None
    opp_due = np.zeros(len(PRODUCTS), np.float32) if OPP_DETAIL else None
    for y in range(10):
        row, orow = farm['tiles'][y], opp['tiles'][y]
        for x in range(10):
            v = tile_ints(row[x], day)
            grid[0, y, x], grid[1, y, x], grid[2, y, x], grid[3, y, x], grid[4, y, x] = v[0], v[1], v[2], v[3], v[4]
            grid[5, y, x], grid[6, y, x], grid[7, y, x], grid[8, y, x], grid[9, y, x] = v[5], v[6], v[7], v[8], v[9]
            grid[13, y, x] = v[10]
            ot = orow[x]
            grid[12, y, x] = tile_ints(ot, day)[0]
            if OPP_DETAIL and isinstance(ot, dict):
                if ot.get('kind') == 'PLANT':
                    product = ot.get('crop')
                else:
                    product = {'GOOSE': 'EGG', 'COW': 'MILK', 'SHEEP': 'WOOL'}.get(ot.get('animal'))
                if product in PRODUCTS:
                    p = PRODUCTS.index(product)
                    opp_counts[p] += 1
                    opp_held[p] += max(0, ot.get('yield_units', 0))
                    kind = ot.get('crop') if ot.get('kind') == 'PLANT' else ot.get('animal')
                    placed = ot.get('planted_day') if ot.get('kind') == 'PLANT' else ot.get('placed_day')
                    if placed is not None:
                        for future in (day + 1, day + 2):
                            since_first = future - placed - FIRST[kind]
                            if kind in PERIOD:
                                if since_first >= 0 and since_first % PERIOD[kind] == 0 and (kind not in CROPS or since_first // PERIOD[kind] < 4):
                                    opp_due[p] += 1
                            elif since_first == 0:
                                opp_due[p] += 1
    pos = [tuple(farm['farmer'])] + [tuple(p) for p in (farm.get('hands') or [])]
    for (x, y) in pos:
        grid[10, y, x] = min(grid[10, y, x] + 1, 15)
    for (x, y) in SHED:
        grid[11, y, x] = 1

    g = np.zeros(NG, np.float32)
    o = 0
    g[o + hour] = 1; o += 24
    g[o + min(day, 29)] = 1; o += 30
    money, omoney = float(farm['money']), float(opp['money'])
    g[o:o + 6] = [np.log1p(max(money, 0)) / 12, min(money, 20000) / 5000, np.log1p(max(omoney, 0)) / 12,
                  (money - omoney) / 20000, step / 720, (day % 3) / 3]; o += 6
    uq = list(farm['unlocked_quadrants'])
    for i, q in enumerate(QUADS):
        g[o + i] = float(q in uq)
    o += 4
    g[o:o + 3] = [_g(farm, 'hires_today') / 14, len(pos) / 14, len(opp.get('hands') or []) / 14]; o += 3
    shed = pv.get('shed') or {}
    for i, it in enumerate(ITEMS):
        n = _g(shed, it)
        g[o + i] = n / 20
        g[o + len(ITEMS) + i] = np.log1p(n) / 5
    o += 2 * len(ITEMS)
    seeds = pv.get('seeds') or {}
    for i, c in enumerate(CROPS):
        g[o + i] = _g(seeds, c) / 5
    o += len(CROPS)
    inv, px = obs['market']['inventory'], obs['market']['prices']
    for i, p in enumerate(PRODUCTS):
        g[o + i] = _g(px, p) / BASE[p]
        g[o + len(PRODUCTS) + i] = max(-3, min(3, (_g(inv, p, 10000) - 10000) / 100))
    o += 2 * len(PRODUCTS)
    shops = list(obs['town']['unlocked_shops'])
    for i, s in enumerate(SHOPS):
        g[o + i] = shops.count(s) / 2
    o += len(SHOPS)
    g[o:o + 3] = [len(shops) / 8, float(bool(shops) and shops[-1] == 'YARN_STORE'), len(opp['unlocked_quadrants']) / 4]; o += 3
    carried = [0, 0, 0]
    for u in (pv.get('inventories') or []):
        for it, n in (u or {}).items():
            carried[0 if it in CROPS else 1 if it in ANIMALS else 2] += n
    g[o:o + 3] = [c / 20 for c in carried]; o += 3
    g[o + min(style, N_STYLE - 1)] = 1; o += N_STYLE
    if EXTRA:
        for u, iv in enumerate(pv.get('inventories') or []):
            at = u < len(pos) and pos[u] in SHED
            for i, it in enumerate(ITEMS):
                n = _g(iv or {}, it)
                g[o + i] += n / 10
                if at:
                    g[o + len(ITEMS) + i] += n / 10
        o += 2 * len(ITEMS)
    if OPP_DETAIL:
        g[o:o + len(PRODUCTS)] = opp_counts / 20
        g[o + len(PRODUCTS):o + 2 * len(PRODUCTS)] = np.log1p(opp_held) / 5
        g[o + 2 * len(PRODUCTS):o + 3 * len(PRODUCTS)] = opp_due / 20
        o += 3 * len(PRODUCTS)
    assert o == NG

    invs = pv.get('inventories') or []
    units = np.zeros((len(pos), NU), np.int16)
    for u, (x, y) in enumerate(pos):
        units[u, 0], units[u, 1], units[u, 2] = min(u, MAX_UNITS - 1), x, y
        iv = invs[u] if u < len(invs) else {}
        for i, it in enumerate(ITEMS):
            units[u, 3 + i] = min(_g(iv or {}, it), 99)
    return grid, g, units


# ---------------------------------------------------------------- unit action vocabulary
MOVES = ['NORTH', 'SOUTH', 'EAST', 'WEST', 'PASS']
SIMPLE = ['WATER', 'HARVEST', 'FERTILIZE', 'DROP', 'DIG', 'BUILD_COOP', 'BUILD_PASTURE', 'FEED', 'COLLECT_FERTILIZER', 'CARE']
VOCAB = MOVES + SIMPLE + ['PLANT ' + c for c in CROPS]
VOCAB += ['PICKUP WHEAT %d' % n for n in (1, 2, 3, 4, 5, 6, 8)]
VOCAB += ['PICKUP FERTILIZER %d' % n for n in (1, 2, 3, 4)]
VOCAB += ['PICKUP %s 1' % a for a in ANIMALS] + ['PLACE %s 1' % a for a in ANIMALS]
VOCAB += ['PLACE FERTILIZER %d' % n for n in (1, 2)]
VOCAB += ['PLACE %s ALL' % p for p in PRODUCTS if p != 'FERTILIZER']
VI = {v: i for i, v in enumerate(VOCAB)}
NV = len(VOCAB)


def unit_token(a):
    """engine unit action -> vocab index (nearest token for rare counts)"""
    if not isinstance(a, list) or not a:
        return VI['PASS']
    op = a[0]
    if op in VI:
        return VI[op]
    if op == 'PLANT' and len(a) > 1 and a[1] in CROPS:
        return VI['PLANT ' + a[1]]
    if op in ('PICKUP', 'PLACE') and len(a) > 1:
        item = a[1]
        n = int(a[2]) if len(a) > 2 else 1
        if op == 'PLACE' and item in PRODUCTS and item != 'FERTILIZER':
            return VI['PLACE %s ALL' % item]
        cands = [v for v in VOCAB if v.startswith('%s %s ' % (op, item))]
        if cands:
            return VI[min(cands, key=lambda v: abs(int(v.split()[-1]) - n))]
    return VI['PASS']


def token_action(k, inv):
    v = VOCAB[k].split()
    if len(v) == 1:
        return [v[0]]
    if v[0] == 'PLANT':
        return v
    if v[2] == 'ALL':
        return [v[0], v[1], max(1, int(_g(inv or {}, v[1])))]
    return [v[0], v[1], int(v[2])]


# ---------------------------------------------------------------- market orders
MKEYS = (['SELL ' + p for p in PRODUCTS] + ['BUY_LAND', 'HIRE'] + ['BUY_ANIMAL ' + a for a in ANIMALS]
         + ['BUY_SEED ' + c for c in CROPS] + ['BUY_PRODUCT WHEAT', 'BUY_PRODUCT FERTILIZER'])
MKI = {k: i for i, k in enumerate(MKEYS)}
NM = len(MKEYS)
BUCKETS = list(range(13)) + [15, 20, 30, 50, 100]       # count classes (representative values)
NB = len(BUCKETS)


def bucket(n):
    return min(range(NB), key=lambda i: (abs(BUCKETS[i] - n), -i))


def market_labels(orders):
    """engine market list -> int8 [NM] count-bucket per order key (summed over repeats)"""
    cnt = [0] * NM
    for o in (orders or [])[:10]:
        if not isinstance(o, list) or not o:
            continue
        if o[0] in ('HIRE', 'BUY_LAND'):
            cnt[MKI[o[0]]] += 1
            continue
        if len(o) < 3:
            continue
        k = o[0] + ' ' + str(o[1])
        if k in MKI:
            try:
                cnt[MKI[k]] += int(o[2])
            except (TypeError, ValueError):
                pass
    return np.array([bucket(c) for c in cnt], np.int8)


def market_orders(classes, shed=None):
    """bucket per key -> engine market list in DSM's usual order: SELL, BUY_LAND, HIRE, animals, seeds, products"""
    out = []
    for k, c in zip(MKEYS, classes):
        n = BUCKETS[int(c)]
        if n <= 0:
            continue
        if k in ('HIRE', 'BUY_LAND'):
            out += [[k]] * n
            continue
        op, item = k.split()
        if op == 'SELL' and shed is not None:
            n = min(n, int(_g(shed, item)))
            if n <= 0:
                continue
        out.append([op, item, n])
    return out[:10]
