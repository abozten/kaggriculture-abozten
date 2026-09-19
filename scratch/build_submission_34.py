"""build_submission_34.py: Packages Submission 34 with embedded pure-NumPy weights,
expert shop router tables, _EQ queue closure, deferred cow state machine, and contention-aware pump capping.
"""
import base64
import os
import tarfile
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    sub32_path = ROOT / 'submissions' / 'submission_32' / 'main.py'
    weights_path = ROOT / 'scratch' / 'sub34_weights.npz'
    out_dir = ROOT / 'submissions' / 'submission_34'
    out_dir.mkdir(parents=True, exist_ok=True)
    out_main = out_dir / 'main.py'
    
    with open(weights_path, 'rb') as f:
        weights_bytes = f.read()
    b85_weights = base64.b85encode(weights_bytes).decode('ascii')
    
    with open(sub32_path, 'r', encoding='utf-8') as f:
        sub32_code = f.read()
        
    sub34_layer = f'''
# ===========================================================================
# SUBMISSION 34: Factorized GRPO Policy with Observable Contention Tracking,
# Expert Shop Router, Deferred Cow State Machine, and Effective-Queue Closure
# ===========================================================================
import io
import base64
import numpy as np

_SUB34_PARENT = agent
del agent

_SUB34_B85_WEIGHTS = """{b85_weights}"""
_SUB34_RAW_WEIGHTS = np.load(io.BytesIO(base64.b85decode(_SUB34_B85_WEIGHTS.strip())))
_SUB34_WEIGHTS = {{k: _SUB34_RAW_WEIGHTS[k] for k in _SUB34_RAW_WEIGHTS.files}}

_SUB34_SHOP_LIST = [
    'BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP',
    'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP', 'YARN_STORE',
]
_SUB34_SHOP_TO_IDX = {{s: i for i, s in enumerate(_SUB34_SHOP_LIST)}}
_SUB34_SHOP_DEMANDS = {{
    'BAKERY': {{'WHEAT': 1, 'EGG': 1}},
    'PIZZA_SHOP': {{'WHEAT': 1, 'MILK': 1, 'TOMATO': 1}},
    'BRUNCH_SPOT': {{'WHEAT': 1, 'EGG': 1, 'STRAWBERRY': 1}},
    'YARN_STORE': {{'WOOL': 2}},
    'ICE_CREAM_SHOP': {{'WHEAT': 1, 'MILK': 1, 'STRAWBERRY': 1}},
    'PET_CAFE': {{'CARROT': 2}},
    'SMOOTHIE_SHOP': {{'MILK': 1, 'STRAWBERRY': 1}},
    'FARMERS_MARKET': {{'WHEAT': 1, 'CARROT': 1, 'TOMATO': 1, 'STRAWBERRY': 1}},
}}
_SUB34_WHEAT_SHOPS = {{'BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP'}}
_SUB34_DAIRY_SHOPS = {{'PIZZA_SHOP', 'ICE_CREAM_SHOP', 'SMOOTHIE_SHOP'}}

# Proven Shop Route Tables
_SUB34_R108_ROUTES = {{
    ('BAKERY', 'BAKERY'): 101, ('BAKERY', 'BRUNCH_SPOT'): 103, ('BAKERY', 'FARMERS_MARKET'): 104,
    ('BAKERY', 'ICE_CREAM_SHOP'): 105, ('BAKERY', 'PET_CAFE'): 106, ('BAKERY', 'PIZZA_SHOP'): 107,
    ('BAKERY', 'SMOOTHIE_SHOP'): 108, ('BAKERY', 'YARN_STORE'): 109, ('BRUNCH_SPOT', 'BAKERY'): 105,
    ('BRUNCH_SPOT', 'BRUNCH_SPOT'): 103, ('BRUNCH_SPOT', 'FARMERS_MARKET'): 110,
    ('BRUNCH_SPOT', 'ICE_CREAM_SHOP'): 105, ('BRUNCH_SPOT', 'PET_CAFE'): 101,
    ('BRUNCH_SPOT', 'PIZZA_SHOP'): 107, ('BRUNCH_SPOT', 'SMOOTHIE_SHOP'): 105,
    ('BRUNCH_SPOT', 'YARN_STORE'): 109, ('FARMERS_MARKET', 'BAKERY'): 111,
    ('FARMERS_MARKET', 'BRUNCH_SPOT'): 112, ('FARMERS_MARKET', 'FARMERS_MARKET'): 104,
    ('FARMERS_MARKET', 'ICE_CREAM_SHOP'): 107, ('FARMERS_MARKET', 'PET_CAFE'): 113,
    ('FARMERS_MARKET', 'PIZZA_SHOP'): 105, ('FARMERS_MARKET', 'SMOOTHIE_SHOP'): 105,
    ('FARMERS_MARKET', 'YARN_STORE'): 114, ('ICE_CREAM_SHOP', 'BAKERY'): 105,
    ('ICE_CREAM_SHOP', 'BRUNCH_SPOT'): 105, ('ICE_CREAM_SHOP', 'FARMERS_MARKET'): 105,
    ('ICE_CREAM_SHOP', 'ICE_CREAM_SHOP'): 105, ('ICE_CREAM_SHOP', 'PET_CAFE'): 105,
    ('ICE_CREAM_SHOP', 'PIZZA_SHOP'): 108, ('ICE_CREAM_SHOP', 'SMOOTHIE_SHOP'): 105,
    ('ICE_CREAM_SHOP', 'YARN_STORE'): 115, ('PET_CAFE', 'BAKERY'): 103,
    ('PET_CAFE', 'BRUNCH_SPOT'): 116, ('PET_CAFE', 'FARMERS_MARKET'): 117,
    ('PET_CAFE', 'ICE_CREAM_SHOP'): 105, ('PET_CAFE', 'PET_CAFE'): 118,
    ('PET_CAFE', 'PIZZA_SHOP'): 107, ('PET_CAFE', 'SMOOTHIE_SHOP'): 105,
    ('PET_CAFE', 'YARN_STORE'): 119, ('PIZZA_SHOP', 'BAKERY'): 120,
    ('PIZZA_SHOP', 'BRUNCH_SPOT'): 105, ('PIZZA_SHOP', 'FARMERS_MARKET'): 121,
    ('PIZZA_SHOP', 'ICE_CREAM_SHOP'): 122, ('PIZZA_SHOP', 'PET_CAFE'): 105,
    ('PIZZA_SHOP', 'PIZZA_SHOP'): 123, ('PIZZA_SHOP', 'SMOOTHIE_SHOP'): 124,
    ('PIZZA_SHOP', 'YARN_STORE'): 125, ('SMOOTHIE_SHOP', 'BAKERY'): 105,
    ('SMOOTHIE_SHOP', 'BRUNCH_SPOT'): 121, ('SMOOTHIE_SHOP', 'FARMERS_MARKET'): 105,
    ('SMOOTHIE_SHOP', 'ICE_CREAM_SHOP'): 105, ('SMOOTHIE_SHOP', 'PET_CAFE'): 105,
    ('SMOOTHIE_SHOP', 'PIZZA_SHOP'): 105, ('SMOOTHIE_SHOP', 'SMOOTHIE_SHOP'): 107,
    ('SMOOTHIE_SHOP', 'YARN_STORE'): 126, ('YARN_STORE', 'BAKERY'): 119,
    ('YARN_STORE', 'BRUNCH_SPOT'): 126, ('YARN_STORE', 'FARMERS_MARKET'): 127,
    ('YARN_STORE', 'ICE_CREAM_SHOP'): 126, ('YARN_STORE', 'PET_CAFE'): 126,
    ('YARN_STORE', 'PIZZA_SHOP'): 128, ('YARN_STORE', 'SMOOTHIE_SHOP'): 126,
    ('YARN_STORE', 'YARN_STORE'): 125
}}
_SUB34_V92_TABLE = {{
    ('BAKERY', 'YARN_STORE'): 9, ('BRUNCH_SPOT', 'YARN_STORE'): 9,
    ('FARMERS_MARKET', 'YARN_STORE'): 9, ('ICE_CREAM_SHOP', 'YARN_STORE'): 9,
    ('PET_CAFE', 'YARN_STORE'): 9, ('PIZZA_SHOP', 'YARN_STORE'): 9,
    ('SMOOTHIE_SHOP', 'YARN_STORE'): 9, ('YARN_STORE', 'BAKERY'): 9,
    ('YARN_STORE', 'BRUNCH_SPOT'): 9, ('YARN_STORE', 'FARMERS_MARKET'): 9,
    ('YARN_STORE', 'ICE_CREAM_SHOP'): 9, ('YARN_STORE', 'PET_CAFE'): 9,
    ('YARN_STORE', 'PIZZA_SHOP'): 9, ('YARN_STORE', 'SMOOTHIE_SHOP'): 9,
    ('YARN_STORE', 'YARN_STORE'): 9
}}
_SUB34_R110_OLD = {{
    ('BAKERY', 'YARN_STORE'): 109, ('BRUNCH_SPOT', 'YARN_STORE'): 109,
    ('FARMERS_MARKET', 'YARN_STORE'): 114, ('ICE_CREAM_SHOP', 'YARN_STORE'): 115,
    ('PET_CAFE', 'YARN_STORE'): 119, ('PIZZA_SHOP', 'YARN_STORE'): 125,
    ('SMOOTHIE_SHOP', 'YARN_STORE'): 126, ('YARN_STORE', 'BAKERY'): 119,
    ('YARN_STORE', 'BRUNCH_SPOT'): 126, ('YARN_STORE', 'FARMERS_MARKET'): 127,
    ('YARN_STORE', 'ICE_CREAM_SHOP'): 126, ('YARN_STORE', 'PET_CAFE'): 126,
    ('YARN_STORE', 'PIZZA_SHOP'): 128, ('YARN_STORE', 'SMOOTHIE_SHOP'): 126,
    ('YARN_STORE', 'YARN_STORE'): 125
}}

_SUB34_PUMP_CAPS = [0, 6, 10, 16, 22]

def _sub34_unit(x, scale):
    return float(np.clip(float(x) / float(scale), 0.0, 1.0))

class _Sub34Tracker:
    def __init__(self):
        self.prev_step = -1
        self.prev_wheat_inv = 100
        self.recent_rival = []
        self.recent_demand = []
        self.eq_conf = 0.0

    def update(self, obs, step, our_prev_buy=0, our_prev_sell=0):
        if step <= self.prev_step: return
        cur_inv = int(obs.get('market', {{}}).get('inventory', {{}}).get('WHEAT', 100))
        t_shops = list(obs.get('town', {{}}).get('unlocked_shops', []) or [])
        w_shops = sum(s in _SUB34_WHEAT_SHOPS for s in t_shops)
        turn_demand = (w_shops if (step % 4 == 0 and step > 0) else 0) + (1 if (step % 24 == 0 and step > 0) else 0)
        if self.prev_step >= 0:
            delta = (self.prev_wheat_inv - cur_inv) - our_prev_buy + our_prev_sell
            rival = max(0, delta - turn_demand)
            if step % 4 == 0 and rival >= 2:
                sig = min(1.0, rival / 6.0)
                self.eq_conf = 0.85 * self.eq_conf + 0.15 * sig
            else:
                self.eq_conf = 0.95 * self.eq_conf
            self.recent_rival.append(rival)
            self.recent_demand.append(turn_demand + rival)
            if len(self.recent_rival) > 24:
                self.recent_rival.pop(0)
                self.recent_demand.pop(0)
        self.prev_step = step
        self.prev_wheat_inv = cur_inv

    def get_contention(self):
        tot_d = sum(self.recent_demand)
        return float(np.clip(sum(self.recent_rival) / max(1.0, float(tot_d)), 0.0, 1.0)) if tot_d > 0 else 0.0

    def get_eq_conf(self):
        return float(np.clip(self.eq_conf, 0.0, 1.0))

def _sub34_features(obs, state=None, step=None, tracker=None):
    if step is None: step = int(obs.get('step', 0))
    state = state or {{}}
    seat = int(obs.get('player', 0))
    farms = obs.get('farms', [{{}}, {{}}])
    our_farm = farms[seat] if seat < len(farms) else {{}}
    opp_farm = farms[1 - seat] if (1 - seat) < len(farms) else {{}}
    private = obs.get('private', {{}})
    shed = private.get('shed', {{}}) or {{}}
    market = obs.get('market', {{}}) or {{}}
    prices = market.get('prices', {{}}) or {{}}
    town = obs.get('town', {{}}) or {{}}
    unlocked_shops = list(town.get('unlocked_shops', []) or [])
    
    vec = np.zeros(79, dtype=np.float32)
    if len(unlocked_shops) >= 1 and unlocked_shops[0] in _SUB34_SHOP_TO_IDX:
        vec[_SUB34_SHOP_TO_IDX[unlocked_shops[0]]] = 1.0
    if len(unlocked_shops) >= 2 and unlocked_shops[1] in _SUB34_SHOP_TO_IDX:
        vec[8 + _SUB34_SHOP_TO_IDX[unlocked_shops[1]]] = 1.0
    if len(unlocked_shops) >= 3 and unlocked_shops[2] in _SUB34_SHOP_TO_IDX:
        vec[16 + _SUB34_SHOP_TO_IDX[unlocked_shops[2]]] = 1.0
        
    demands = {{'WHEAT': 0, 'MILK': 0, 'WOOL': 0, 'EGG': 0, 'STRAWBERRY': 0, 'CARROT': 0, 'TOMATO': 0}}
    for sh in unlocked_shops:
        for item, q in _SUB34_SHOP_DEMANDS.get(sh, {{}}).items():
            demands[item] = demands.get(item, 0) + q
            
    vec[24] = _sub34_unit(demands['WHEAT'], 4.0)
    vec[25] = _sub34_unit(demands['MILK'], 4.0)
    vec[26] = _sub34_unit(demands['WOOL'], 4.0)
    vec[27] = _sub34_unit(demands['EGG'], 4.0)
    vec[28] = _sub34_unit(demands['STRAWBERRY'], 4.0)
    vec[29] = _sub34_unit(demands['CARROT'], 4.0)
    vec[30] = _sub34_unit(demands['TOMATO'], 4.0)
    vec[31] = 1.0 if 'YARN_STORE' in unlocked_shops else 0.0
    vec[32] = 1.0 if any(s in ('BAKERY', 'BRUNCH_SPOT') for s in unlocked_shops) else 0.0
    vec[33] = 1.0 if any(s in _SUB34_DAIRY_SHOPS for s in unlocked_shops) else 0.0
    num_wheat = sum(s in _SUB34_WHEAT_SHOPS for s in unlocked_shops)
    vec[34] = _sub34_unit(num_wheat, 5.0)
    vec[35] = _sub34_unit(len(unlocked_shops), 8.0)
    
    our_money = float(our_farm.get('money', 0.0))
    vec[36] = _sub34_unit(np.log1p(max(0.0, our_money)), np.log1p(200_000.0))
    vec[37] = _sub34_unit(step, 720.0)
    vec[38] = _sub34_unit(step % 24, 24.0)
    vec[39] = 1.0 if seat == 0 else 0.0
    vec[40] = _sub34_unit(len(our_farm.get('unlocked_quadrants', ['NW']) or ['NW']), 4.0)
    vec[41] = _sub34_unit(1 + len(our_farm.get('hands', []) or []), 10.0)
    vec[42] = _sub34_unit(shed.get('WHEAT', 0), 100.0)
    vec[43] = _sub34_unit(shed.get('MILK', 0), 40.0)
    vec[44] = _sub34_unit(shed.get('WOOL', 0), 40.0)
    vec[45] = _sub34_unit(shed.get('EGG', 0), 40.0)
    vec[46] = _sub34_unit(shed.get('STRAWBERRY', 0), 40.0)
    vec[47] = _sub34_unit(shed.get('CARROT', 0), 60.0)
    vec[48] = _sub34_unit(shed.get('TOMATO', 0), 60.0)
    vec[49] = _sub34_unit(shed.get('MELON', 0), 30.0)
    vec[50] = _sub34_unit(shed.get('FERTILIZER', 0), 100.0)
    
    vec[51] = _sub34_unit(prices.get('WHEAT', 0), 30.0)
    vec[52] = _sub34_unit(prices.get('MILK', 0), 80.0)
    vec[53] = _sub34_unit(prices.get('WOOL', 0), 120.0)
    vec[54] = _sub34_unit(prices.get('EGG', 0), 50.0)
    vec[55] = _sub34_unit(prices.get('STRAWBERRY', 0), 60.0)
    vec[56] = _sub34_unit(prices.get('CARROT', 0), 50.0)
    vec[57] = _sub34_unit(prices.get('TOMATO', 0), 120.0)
    vec[58] = _sub34_unit(prices.get('MELON', 0), 60.0)
    
    opp_money = float(opp_farm.get('money', 0.0))
    vec[59] = _sub34_unit(np.log1p(max(0.0, opp_money)), np.log1p(200_000.0))
    vec[60] = float(np.tanh((our_money - opp_money) / 10_000.0))
    vec[61] = 1.0 if (state.get('opp_pumper_detected', False) or (state.get('adv', {{}}).get('hits', 0) >= 1)) else 0.0
    
    current_route = state.get('route')
    if current_route is not None:
        vec[62] = 1.0
        r = int(current_route)
        if 100 <= r <= 110: vec[63] = 1.0
        elif 111 <= r <= 115: vec[64] = 1.0
        elif 116 <= r <= 120: vec[65] = 1.0
        elif 121 <= r <= 126: vec[66] = 1.0
        elif 0 <= r <= 4: vec[67] = 1.0
        else: vec[68] = 1.0
    else:
        vec[62] = 0.0
        
    amode = state.get('animal_mode') or state.get('mode')
    if amode == 'HOLD': vec[70] = 1.0
    elif amode == 'SHEEP': vec[71] = 1.0
    elif amode in ('COW', 'COWS'): vec[72] = 1.0
    else: vec[69] = 1.0
    
    struct_cnt = sum(1 for row in our_farm.get('tiles', []) or [] for t in row if isinstance(t, dict) and (t.get('kind') in ('COOP', 'PASTURE') or t.get('animal')))
    vec[73] = _sub34_unit(struct_cnt, 10.0)
    total_shed = sum(float(v) for v in shed.values())
    vec[74] = _sub34_unit(max(0.0, 100.0 - total_shed), 100.0)
    
    contention = tracker.get_contention() if tracker else float(state.get('wheat_contention', 0.0))
    vec[75] = float(np.clip(contention, 0.0, 1.0))
    eq_conf = tracker.get_eq_conf() if tracker else float(state.get('eq_conf', 0.0))
    vec[76] = float(np.clip(eq_conf, 0.0, 1.0))
    exit_demand = num_wheat * 6 + 1
    vec[77] = _sub34_unit(exit_demand, 20.0)
    post_cow = our_money - 2500.0 - 3000.0
    vec[78] = float(np.tanh(post_cow / 5000.0))
    return vec

class _Sub34Net:
    def __init__(self, w):
        self.w = w
    def _silu(self, x):
        return x / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))
    def _ln(self, x, weight, bias, eps=1e-5):
        m = np.mean(x, axis=-1, keepdims=True)
        v = np.var(x, axis=-1, keepdims=True)
        return weight * ((x - m) / np.sqrt(v + eps)) + bias
    def trunk(self, x):
        h = np.dot(x, self.w['fc1.weight'].T) + self.w['fc1.bias']
        h = self._ln(h, self.w['ln1.weight'], self.w['ln1.bias'])
        h = self._silu(h)
        h = np.dot(h, self.w['fc2.weight'].T) + self.w['fc2.bias']
        h = self._silu(h)
        return h
    def predict(self, x, head, mask=None):
        h = self.trunk(x)
        names = ['route_head', 'animal_head', 'pump_head', 'horizon_head']
        w, b = self.w[f'{{names[head]}}.weight'], self.w[f'{{names[head]}}.bias']
        logits = np.dot(h, w.T) + b
        if mask is not None:
            logits[~mask] = -1e8
        return int(np.argmax(logits))

_SUB34_NET = _Sub34Net(_SUB34_WEIGHTS)
_SUB34_STATE = {{}}
_SUB34_TRACKERS = {{}}

def _sub34_router(observation, step, state):
    seat = int(observation['player'])
    if step == 2:
        try:
            _rv = observation['farms'][1 - seat]
            state['rkey'] = (round(float(_rv['money']), 3), int(observation['market']['inventory']['WHEAT']))
        except Exception:
            state['rkey'] = None
            
    if step >= 144 and not state.get('day6'):
        shops = tuple((observation.get('town', {{}}).get('unlocked_shops', []) or [])[:2])
        use_new = shops.count('YARN_STORE') <= 0
        state['expert'] = 'EXP240' if use_new else 'V39'
        r = _SUB34_R108_ROUTES.get(shops, 100) if use_new else _SUB34_R110_OLD.get(shops, 0)
        r = _SUB34_V92_TABLE.get(shops, r)
        if 'YARN_STORE' in shops and state.get('rkey') in _V93_ROUTE_BY_RIVAL:
            r = _V93_ROUTE_BY_RIVAL[state['rkey']]
        state['route'] = r
        state['day6'] = True
        
        st = _SUB34_STATE.get(seat, {{}})
        st['route'] = r
        st['route_decided'] = True
        
    if step >= 648 and not state.get('day27'):
        state['route'] = 2
        state['day27'] = True
    return state.get('route', 100)

if hasattr(_IMPL, 'chassis'):
    _IMPL.chassis.router = _sub34_router

_ORIG_SUB31_PUMP = _sub31_pump
def _sub34_pump_hook(obs, action, adv):
    step = int(obs['step'])
    seat = int(obs['player'])
    st = _SUB34_STATE.get(seat, {{}})
    res = _ORIG_SUB31_PUMP(obs, action, adv)
    if step < 360:
        return res  # CRITICAL: Preserve opening cash wash
    
    cap = st.get('pump_cap', 22)
    market = res.get('market', [])
    for o in market:
        if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT':
            if int(o[2]) > cap:
                o[2] = cap
    return res

_sub31_pump = _sub34_pump_hook

# Effective Queue Closure for perfect trade hole-filling
_EQ_ITEMS = frozenset(("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"))

def _sub34_eq_close(obs, action):
    if not isinstance(action, dict): return action
    market = action.get("market") or []
    if len(market) < 2: return action
    
    projected = dict(projected_shed(action, FarmView(obs)))
    remaining = {{item: max(0, int(projected.get(item, 0))) for item in _EQ_ITEMS}}
    revised = []
    
    for raw in market:
        order = list(raw) if isinstance(raw, (list, tuple)) else raw
        if isinstance(order, list) and len(order) >= 3 and order[0] == "SELL" and order[1] in _EQ_ITEMS:
            requested = max(0, int(order[2]))
            qty = min(requested, remaining[order[1]])
            remaining[order[1]] -= qty
            if qty <= 0:
                revised.append([])
            else:
                revised.append(order)
        else:
            revised.append(order)
            
    holes = []
    for index, order in enumerate(revised):
        if not order:
            holes.append(index)
            continue
        movable = isinstance(order, list) and len(order) >= 3 and order[0] == "SELL" and order[1] in _EQ_ITEMS and int(order[2]) > 0
        if not movable or not holes:
            continue
        target = holes.pop(0)
        revised[target] = order
        revised[index] = []
        holes.append(index)
        
    if revised == market:
        return action
    return dict(action, market=revised)

def agent(observation, configuration=None):
    seat = int(observation['player'])
    step = int(observation['step'])
    st = _SUB34_STATE.get(seat)
    if st is None or step <= st.get('step', -1):
        st = _SUB34_STATE[seat] = {{
            'step': -1, 'route_decided': False, 'animal_decided': False,
            'cow_pending': False, 'pump_cap': 22, 'prev_buy': 0, 'prev_sell': 0
        }}
        _SUB34_TRACKERS[seat] = _Sub34Tracker()
    st['step'] = step
    trk = _SUB34_TRACKERS[seat]
    trk.update(observation, step, st.get('prev_buy', 0), st.get('prev_sell', 0))

    money = float(observation['farms'][seat]['money'])

    # Deferred cow commitment execution
    if st.get('cow_pending') and money >= 5500.0 and step <= 552:
        st['cow_pending'] = False
        st['animal_mode'] = 'COW'
        if '_HD2_STATE' in globals():
            _HD2_STATE[seat] = {{'mode': 'COW', 'step': step, 'decided': True, 'inv': {{}}, 'pending': [], 'sites': {{}}}}

    # Days 11-14 Animal Decision
    if 264 <= step <= 336 and step % 24 == 0 and not st['animal_decided']:
        has_space = any(t is None or (isinstance(t, dict) and t.get('kind') in ('WEED', 'PASTURE')) 
                        for row in observation['farms'][seat]['tiles'] for t in row)
        feat = _sub34_features(observation, state=st, step=step, tracker=trk)
        mask = np.array([True, (money >= 2500.0 and has_space), (money >= 5500.0 and has_space), has_space], dtype=bool)
        act = _SUB34_NET.predict(feat, 1, mask)
        st['animal_decided'] = True
        
        if act == 1:
            st['animal_mode'] = 'SHEEP'
            if '_HD2_STATE' in globals():
                _HD2_STATE[seat] = {{'mode': 'SHEEP', 'step': step, 'decided': True, 'inv': {{}}, 'pending': [], 'sites': {{}}}}
        elif act == 2:
            st['animal_mode'] = 'COW'
            if '_HD2_STATE' in globals():
                _HD2_STATE[seat] = {{'mode': 'COW', 'step': step, 'decided': True, 'inv': {{}}, 'pending': [], 'sites': {{}}}}
        elif act == 3:
            st['animal_mode'] = 'DEFER_COW'
            st['cow_pending'] = True
        else:
            st['animal_mode'] = 'HOLD'

    # Steps 360-710 Wheat Pump Capping
    if 360 <= step <= 710 and step % 4 == 0:
        town_shops = list(observation.get('town', {{}}).get('unlocked_shops', []) or [])
        if any(s in _SUB34_WHEAT_SHOPS for s in town_shops):
            feat = _sub34_features(observation, state=st, step=step, tracker=trk)
            shed = observation.get('private', {{}}).get('shed', {{}}) or {{}}
            room = max(0, 100 - sum(shed.values()) - 10)
            avail_cash = max(0.0, money - 2500.0)
            price = float(observation.get('market', {{}}).get('prices', {{}}).get('WHEAT', 15)) + 3.0
            p_mask = [True] + [(room >= cap and avail_cash >= cap * price) for cap in _SUB34_PUMP_CAPS[1:]]
            act = _SUB34_NET.predict(feat, 2, np.array(p_mask, dtype=bool))
            st['pump_cap'] = _SUB34_PUMP_CAPS[act]

    # Call parent sub32 agent (which runs all verified deterministic layers)
    result = _SUB34_PARENT(observation, configuration)
    
    # Apply EQ close for optimal order execution
    try:
        result = _sub34_eq_close(observation, result)
    except Exception:
        pass
        
    # Track order volume for next turn
    st['prev_buy'] = sum(int(o[2]) for o in result.get('market', []) if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT')
    st['prev_sell'] = sum(int(o[2]) for o in result.get('market', []) if len(o) >= 3 and o[0] == 'SELL' and o[1] == 'WHEAT')
    return result

agent = globals().pop('agent')
'''

    full_code = sub32_code + '\n' + sub34_layer
    with open(out_main, 'w', encoding='utf-8') as f:
        f.write(full_code)
    print(f"Wrote {out_main} ({len(full_code)} chars)", flush=True)
    
    # Archive into tar.gz
    tar_path = out_dir / 'submission.tar.gz'
    with tarfile.open(tar_path, 'w:gz') as tar:
        tar.add(out_main, arcname='main.py')
    print(f"Wrote {tar_path} ({os.path.getsize(tar_path)} bytes)", flush=True)
    
    # Checksum and manifest update
    sha_main = hashlib.sha256(full_code.encode('utf-8')).hexdigest()
    with open(tar_path, 'rb') as f:
        sha_tar = hashlib.sha256(f.read()).hexdigest()
        
    manifest_path = ROOT / 'submissions' / 'build_manifest.json'
    manifest = {}
    if manifest_path.exists():
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
            
    manifest['submission_34'] = {
        'built_at': '2026-09-20T00:43:00Z',
        'main_sha256': sha_main,
        'tar_sha256': sha_tar,
        'description': 'Submission 34: Factorized GRPO Policy with Observable Contention Tracking, Expert Shop Router, Deferred Cow State Machine, and Effective-Queue Closure'
    }
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)
    print(f"Updated build_manifest.json successfully!", flush=True)


if __name__ == '__main__':
    main()
