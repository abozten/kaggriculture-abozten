"""features_v3.py: Frozen 79-feature vector extractor for Submission 34 TownPolicyNet.

Schema: FEATURE_VERSION = 3
Total input dimension: exactly 79 floats, strictly normalized in [-1.0, 1.0] or [0.0, 1.0].
Includes rolling wheat contention, continuous EQ consumer confidence EWMA,
wheat exit demand capacity, and post-cow investment liquidity.
Only consumes legally observable public observation fields.
"""
import numpy as np

FEATURE_VERSION = 3
FEATURE_DIM = 79

SHOP_LIST = [
    'BAKERY',
    'BRUNCH_SPOT',
    'FARMERS_MARKET',
    'ICE_CREAM_SHOP',
    'PET_CAFE',
    'PIZZA_SHOP',
    'SMOOTHIE_SHOP',
    'YARN_STORE',
]
SHOP_TO_IDX = {shop: i for i, shop in enumerate(SHOP_LIST)}

SHOP_DEMANDS = {
    'BAKERY': {'WHEAT': 1, 'EGG': 1},
    'PIZZA_SHOP': {'WHEAT': 1, 'MILK': 1, 'TOMATO': 1},
    'BRUNCH_SPOT': {'WHEAT': 1, 'EGG': 1, 'STRAWBERRY': 1},
    'YARN_STORE': {'WOOL': 2},
    'ICE_CREAM_SHOP': {'WHEAT': 1, 'MILK': 1, 'STRAWBERRY': 1},
    'PET_CAFE': {'CARROT': 2},
    'SMOOTHIE_SHOP': {'MILK': 1, 'STRAWBERRY': 1},
    'FARMERS_MARKET': {'WHEAT': 1, 'CARROT': 1, 'TOMATO': 1, 'STRAWBERRY': 1},
}

WHEAT_CONSUMER_SHOPS = {'BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP'}
DAIRY_SHOPS = {'PIZZA_SHOP', 'ICE_CREAM_SHOP', 'SMOOTHIE_SHOP'}

# Sub 34 Canonical animal action indexing
ANIMAL_HOLD = 0
ANIMAL_SHEEP_NOW = 1
ANIMAL_COW_NOW = 2
ANIMAL_DEFER_COW = 3
ANIMAL_MODES = ['HOLD', 'SHEEP', 'COW', 'DEFER_COW']

# Sub 34 Refined pump action space
PUMP_CAPS = [0, 6, 10, 16, 22]
HORIZON_STEPS = [8, 16, 24, 40]

# 5 semantic route families + 1 other = 6 dimensions
ROUTE_FAMILIES = [
    'aggressive_sheep',     # routes [100..110]
    'dairy_specialty',      # routes [111..115]
    'crop_scale',           # routes [116..120]
    'hybrid',               # routes [121..126]
    'terminal_conservative',# routes [0..4]
    'other',                # remaining route IDs
]
ROUTE_FAMILY_TO_IDX = {f: i for i, f in enumerate(ROUTE_FAMILIES)}

def get_route_family(route_id):
    if route_id is None or route_id < 0:
        return None
    r = int(route_id)
    if 100 <= r <= 110:
        return 'aggressive_sheep'
    elif 111 <= r <= 115:
        return 'dairy_specialty'
    elif 116 <= r <= 120:
        return 'crop_scale'
    elif 121 <= r <= 126:
        return 'hybrid'
    elif 0 <= r <= 4:
        return 'terminal_conservative'
    else:
        return 'other'


def unit(x, scale):
    """Guarantees strictly bounded values in [0.0, 1.0]."""
    return float(np.clip(float(x) / float(scale), 0.0, 1.0))


def has_valid_animal_space(tiles, wanted_kind='PASTURE'):
    """Checks if farm grid has an empty space or existing empty structure for the animal."""
    for row in tiles:
        for t in row:
            if t is None:
                return True
            if isinstance(t, dict):
                if t.get('kind') == wanted_kind and not t.get('animal'):
                    return True
                if t.get('kind') == 'WEED':
                    return True
    return False


def animal_mask(obs, state=None):
    """Physical-only boolean feasibility mask for animal head [HOLD=0, SHEEP=1, COW=2, DEFER=3]."""
    seat = int(obs.get('player', 0))
    farm = obs.get('farms', [{}, {}])[seat]
    money = float(farm.get('money', 0.0))
    tiles = farm.get('tiles', []) or []
    has_space = has_valid_animal_space(tiles, 'PASTURE')
    
    sheep_ok = (money >= 2500.0) and has_space
    cow_now_ok = (money >= 5500.0) and has_space  # pasture ($1000) + cow ($1500) + $3000 reserve
    defer_ok = has_space                          # can declare cow intent even if cash is currently tight
    
    return np.array([True, sheep_ok, cow_now_ok, defer_ok], dtype=bool)


def pump_mask(obs, state=None):
    """Physical-only boolean feasibility mask for pump head [0, 6, 10, 16, 22]."""
    seat = int(obs.get('player', 0))
    farm = obs.get('farms', [{}, {}])[seat]
    money = float(farm.get('money', 0.0))
    shed = obs.get('private', {}).get('shed', {}) or {}
    prices = obs.get('market', {}).get('prices', {}) or {}
    wheat_price = float(prices.get('WHEAT', 15)) + 3.0
    town_shops = list(obs.get('town', {}).get('unlocked_shops', []) or [])
    num_wheat_shops = sum(s in WHEAT_CONSUMER_SHOPS for s in town_shops)
    
    room = max(0, 100 - sum(shed.values()) - 10)  # leave 10 safety buffer
    avail_cash = max(0.0, money - 2500.0)         # reserve baseline liquidity
    
    caps = [0, 6, 10, 16, 22]
    mask = []
    for cap in caps:
        if cap == 0:
            mask.append(True)
        elif num_wheat_shops == 0:
            mask.append(False)
        else:
            est_cost = cap * wheat_price
            legal = (room >= cap) and (avail_cash >= est_cost)
            mask.append(legal)
    return np.array(mask, dtype=bool)


def horizon_mask(obs, step=None):
    """Physical-only boolean feasibility mask for horizon head [8, 16, 24, 40]."""
    if step is None:
        step = int(obs.get('step', 0))
    return np.array([True, True, True, step <= 680], dtype=bool)


class RivalBehaviorTracker:
    """Monitors legally observable market inventory movements to track rival contention and _EQ behavior."""
    def __init__(self):
        self.prev_step = -1
        self.prev_wheat_inv = 100
        self.recent_rival_consumed = []    # 24-turn rolling buffer
        self.recent_total_demand = []      # 24-turn rolling buffer
        self.eq_confidence = 0.0           # EWMA in [0.0, 1.0]

    def update(self, obs, step, our_prev_buy=0, our_prev_sell=0):
        if step <= self.prev_step:
            return
        
        cur_wheat_inv = int(obs.get('market', {}).get('inventory', {}).get('WHEAT', 100))
        town_shops = list(obs.get('town', {}).get('unlocked_shops', []) or [])
        wheat_shops = sum(s in WHEAT_CONSUMER_SHOPS for s in town_shops)
        
        # Town demand per shop interval (every 4 turns): 1 per wheat shop + 1 town center every 24
        turn_demand = 0
        if step % 4 == 0 and step > 0:
            turn_demand += wheat_shops
        if step % 24 == 0 and step > 0:
            turn_demand += 1
            
        # Inventory movement accounting: delta = prev - cur - our_buys + our_sells
        if self.prev_step >= 0:
            delta = (self.prev_wheat_inv - cur_wheat_inv) - our_prev_buy + our_prev_sell
            # Rival consumption beyond baseline town consumption
            rival_consumption = max(0, delta - turn_demand)
            
            # _EQ signature: unexpected consumption strictly on turn intervals step % 4 == 0
            if step % 4 == 0 and rival_consumption >= 2:
                # Rival consumed into town book without market buy orders
                sig = min(1.0, rival_consumption / 6.0)
                self.eq_confidence = 0.85 * self.eq_confidence + 0.15 * sig
            else:
                self.eq_confidence = 0.95 * self.eq_confidence
                
            self.recent_rival_consumed.append(rival_consumption)
            self.recent_total_demand.append(turn_demand + rival_consumption)
            
            # Keep rolling window to 24 turns
            if len(self.recent_rival_consumed) > 24:
                self.recent_rival_consumed.pop(0)
                self.recent_total_demand.pop(0)
                
        self.prev_step = step
        self.prev_wheat_inv = cur_wheat_inv

    def get_contention_ratio(self):
        tot_rival = sum(self.recent_rival_consumed)
        tot_demand = sum(self.recent_total_demand)
        if tot_demand <= 0:
            return 0.0
        return float(np.clip(tot_rival / max(1.0, float(tot_demand)), 0.0, 1.0))

    def get_eq_confidence(self):
        return float(np.clip(self.eq_confidence, 0.0, 1.0))


def extract_features(obs, state=None, step=None, tracker=None):
    """Extracts a strictly normalized (79,) float32 vector from observation and internal state.
    
    Args:
        obs: Kaggle environment observation dict.
        state: Optional agent internal state dict.
        step: Optional step override (defaults to obs['step']).
        tracker: Optional RivalBehaviorTracker instance.
    
    Returns:
        np.ndarray of shape (79,), dtype np.float32.
    """
    if step is None:
        step = int(obs.get('step', 0))
    state = state or {}
    
    seat = int(obs.get('player', 0))
    farms = obs.get('farms', [{}, {}])
    our_farm = farms[seat] if seat < len(farms) else {}
    opp_farm = farms[1 - seat] if (1 - seat) < len(farms) else {}
    
    private = obs.get('private', {})
    shed = private.get('shed', {}) or {}
    market = obs.get('market', {}) or {}
    prices = market.get('prices', {}) or {}
    town = obs.get('town', {}) or {}
    unlocked_shops = list(town.get('unlocked_shops', []) or [])
    
    vec = np.zeros(FEATURE_DIM, dtype=np.float32)
    
    # -------------------------------------------------------------
    # 1. Town Shop Encodings (Indices 0..23: 24 floats)
    # -------------------------------------------------------------
    if len(unlocked_shops) >= 1 and unlocked_shops[0] in SHOP_TO_IDX:
        vec[SHOP_TO_IDX[unlocked_shops[0]]] = 1.0
    if len(unlocked_shops) >= 2 and unlocked_shops[1] in SHOP_TO_IDX:
        vec[8 + SHOP_TO_IDX[unlocked_shops[1]]] = 1.0
    if len(unlocked_shops) >= 3 and unlocked_shops[2] in SHOP_TO_IDX:
        vec[16 + SHOP_TO_IDX[unlocked_shops[2]]] = 1.0
        
    # -------------------------------------------------------------
    # 2. Town Product Demands & Composites (Indices 24..35: 12 floats)
    # -------------------------------------------------------------
    demands = {'WHEAT': 0, 'MILK': 0, 'WOOL': 0, 'EGG': 0, 'STRAWBERRY': 0, 'CARROT': 0, 'TOMATO': 0}
    for shop in unlocked_shops:
        for item, qty in SHOP_DEMANDS.get(shop, {}).items():
            demands[item] = demands.get(item, 0) + qty
            
    vec[24] = unit(demands['WHEAT'], 4.0)
    vec[25] = unit(demands['MILK'], 4.0)
    vec[26] = unit(demands['WOOL'], 4.0)
    vec[27] = unit(demands['EGG'], 4.0)
    vec[28] = unit(demands['STRAWBERRY'], 4.0)
    vec[29] = unit(demands['CARROT'], 4.0)
    vec[30] = unit(demands['TOMATO'], 4.0)
    
    vec[31] = 1.0 if 'YARN_STORE' in unlocked_shops else 0.0
    vec[32] = 1.0 if any(s in ('BAKERY', 'BRUNCH_SPOT') for s in unlocked_shops) else 0.0
    vec[33] = 1.0 if any(s in DAIRY_SHOPS for s in unlocked_shops) else 0.0
    
    num_wheat_shops = sum(s in WHEAT_CONSUMER_SHOPS for s in unlocked_shops)
    vec[34] = unit(num_wheat_shops, 5.0)
    vec[35] = unit(len(unlocked_shops), 8.0)
    
    # -------------------------------------------------------------
    # 3. Dynamic Game State (Indices 36..55: 20 floats)
    # -------------------------------------------------------------
    our_money = float(our_farm.get('money', 0.0))
    vec[36] = unit(np.log1p(max(0.0, our_money)), np.log1p(200_000.0))
    vec[37] = unit(step, 720.0)
    vec[38] = unit(step % 24, 24.0)
    vec[39] = 1.0 if seat == 0 else 0.0
    
    unlocked_quads = our_farm.get('unlocked_quadrants', ['NW']) or ['NW']
    vec[40] = unit(len(unlocked_quads), 4.0)
    
    hands = our_farm.get('hands', []) or []
    vec[41] = unit(1 + len(hands), 10.0)
    
    # Shed items
    vec[42] = unit(shed.get('WHEAT', 0), 100.0)
    vec[43] = unit(shed.get('MILK', 0), 40.0)
    vec[44] = unit(shed.get('WOOL', 0), 40.0)
    vec[45] = unit(shed.get('EGG', 0), 40.0)
    vec[46] = unit(shed.get('STRAWBERRY', 0), 40.0)
    vec[47] = unit(shed.get('CARROT', 0), 60.0)
    vec[48] = unit(shed.get('TOMATO', 0), 60.0)
    vec[49] = unit(shed.get('MELON', 0), 30.0)
    vec[50] = unit(shed.get('FERTILIZER', 0), 100.0)
    
    # Prices
    vec[51] = unit(prices.get('WHEAT', 0), 30.0)
    vec[52] = unit(prices.get('MILK', 0), 80.0)
    vec[53] = unit(prices.get('WOOL', 0), 120.0)
    vec[54] = unit(prices.get('EGG', 0), 50.0)
    vec[55] = unit(prices.get('STRAWBERRY', 0), 60.0)
    
    # -------------------------------------------------------------
    # 4. Macro State & Route Categoricals (Indices 56..68: 13 floats)
    # -------------------------------------------------------------
    vec[56] = unit(prices.get('CARROT', 0), 50.0)
    vec[57] = unit(prices.get('TOMATO', 0), 120.0)
    vec[58] = unit(prices.get('MELON', 0), 60.0)
    
    opp_money = float(opp_farm.get('money', 0.0))
    vec[59] = unit(np.log1p(max(0.0, opp_money)), np.log1p(200_000.0))
    vec[60] = float(np.tanh((our_money - opp_money) / 10_000.0))
    
    # Rival pumper detection
    opp_pumper = state.get('opp_pumper_detected', False) or (state.get('adv', {}).get('hits', 0) >= 1)
    vec[61] = 1.0 if opp_pumper else 0.0
    
    # Route representation: route_is_selected (62) + 6-family one-hot (63..68)
    current_route = state.get('route')
    if current_route is not None:
        vec[62] = 1.0
        family = get_route_family(current_route)
        if family in ROUTE_FAMILY_TO_IDX:
            vec[63 + ROUTE_FAMILY_TO_IDX[family]] = 1.0
    else:
        vec[62] = 0.0
        
    # -------------------------------------------------------------
    # 5. Animal Commitment & Structures (Indices 69..74: 6 floats)
    # -------------------------------------------------------------
    animal_mode = state.get('animal_mode') or state.get('mode')
    if animal_mode == 'HOLD':
        vec[70] = 1.0
    elif animal_mode == 'SHEEP':
        vec[71] = 1.0
    elif animal_mode in ('COW', 'COWS'):
        vec[72] = 1.0
    else:
        vec[69] = 1.0  # uncommitted
        
    tiles = our_farm.get('tiles', []) or []
    struct_cnt = sum(1 for row in tiles for t in row if isinstance(t, dict) and (t.get('kind') in ('COOP', 'PASTURE') or t.get('animal')))
    vec[73] = unit(struct_cnt, 10.0)
    total_shed = sum(float(v) for v in shed.values())
    vec[74] = unit(max(0.0, 100.0 - total_shed), 100.0)
    
    # -------------------------------------------------------------
    # 6. Behavioral Contention & Liquidity (Indices 75..78: 4 floats)
    # -------------------------------------------------------------
    # 75: wheat_contention_ratio: rolling 24-step rival consumption / demand
    contention = tracker.get_contention_ratio() if tracker else float(state.get('wheat_contention', 0.0))
    vec[75] = float(np.clip(contention, 0.0, 1.0))
    
    # 76: eq_consumer_confidence: continuous EWMA confidence in [0.0, 1.0]
    eq_conf = tracker.get_eq_confidence() if tracker else float(state.get('eq_confidence', 0.0))
    vec[76] = float(np.clip(eq_conf, 0.0, 1.0))
    
    # 77: wheat_exit_demand: estimated town demand in next 24 turns (interval demand * 6 + 1)
    exit_demand = num_wheat_shops * 6 + 1
    vec[77] = unit(exit_demand, 20.0)
    
    # 78: post_cow_liquidity: exact post-cow cash = money - $2,500 (pasture+cow) - $3,000 (reserve)
    post_cow_cash = our_money - 2500.0 - 3000.0
    vec[78] = float(np.tanh(post_cow_cash / 5000.0))
    
    return vec.astype(np.float32)

