#!/usr/bin/env python3
"""Build sub 58 variants of the V233 sheep-crew worker (wool delivery timing).

    python submissions/submission_62/tools/build.py NAME [NAME ...]

  nc   drop COLLECT_FERTILIZER from the crew worker (cha22 / evgen / master_v3 do this)
  dc   collect fertilizer only while not carrying wool: deliver the wool first, collect after
  hf   dc + on wool days harvest every sheep before feeding / caring, then deliver the wool
  tj   day-18 tomato gate (CXTB) counts what our 80 units take off the rival's standing tomato
       crop as value too (margin-aware: joining a rival's tomato plan halves its price)
  tf   follow: switch to the tomato tape on day 11 only when the rival plants tomatoes that day
  ts / ts2  day-11 strawberry block -> tomato (the rivals' tomato tape) when >= 1 / 2 tomato
       shops (PIZZA_SHOP, FARMERS_MARKET) are open and TOMATO quotes >= base; sells tomato stock
Variants combine with '+': e.g. nc+tj.
Output: submissions/submission_62/build/NAME/main.py
"""
import os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
BASE = os.path.join(ROOT, 'submissions', 'submission_58', 'dist', 'main.py')
OUT = os.path.join(ROOT, 'submissions', 'submission_62', 'build')

COLLECT = "            elif tile['fertilizer_available']:command=['COLLECT_FERTILIZER']\n"
TASKS = """    if tasks:
        _,_,target,command=min(tasks);return _v219_walk(pos,target) or command
    if cargo:return _v219_walk(pos,home) or ['PLACE',cargo[0],inv[cargo[0]]]
    return ['PASS']
"""
HF = """    # sub 62 hf: on a wool day harvest every sheep first and put the wool in the shed
    # before the feed / care round, so it sells ahead of a rival crew's lot.
    if not tasks or tasks[0] is not None:
        crop=[(abs(pos[0]-x)+abs(pos[1]-y),targets.index((x,y)),(x,y),['HARVEST']) for x,y in targets
              if isinstance(farm['tiles'][y][x],dict) and farm['tiles'][y][x].get('animal')=='SHEEP' and farm['tiles'][y][x].get('yield_units')]
        if crop:
            _,_,target,command=min(crop);return _v219_walk(pos,target) or command
        if inv.get('WOOL',0) and step%24<20:return _v219_walk(pos,home) or ['PLACE','WOOL',inv['WOOL']]
    if tasks:
        _,_,target,command=min(tasks);return _v219_walk(pos,target) or command
    if cargo:return _v219_walk(pos,home) or ['PLACE',cargo[0],inv[cargo[0]]]
    return ['PASS']
"""

TJ_OLD = "    if _cxtb_expected_revenue(obs) < _CXTB_MIN_REVENUE:\n        return False\n"
TJ_NEW = "    if _cxtb_expected_revenue(obs) + _tj_damage(obs) < _CXTB_MIN_REVENUE:\n        return False\n"
TJ_FN = """
def _tj_damage(obs):
    \"\"\"sub 62 tj: coins the rival's standing tomato crop loses to our 80 units (same path model).\"\"\"
    try:
        theirs = _cxtb_their_supply(obs, max(_CXTB_HARVEST_DAYS))
        if not theirs:
            return 0.0
        day = int(obs['step']) // 24
        out = []
        for ours in (False, True):
            inventory = float(obs['market']['inventory']['TOMATO'])
            shops = float(sum(s in ('PIZZA_SHOP', 'FARMERS_MARKET') for s in obs['town']['unlocked_shops']))
            pending = {22: 0.25, 24: 0.25}
            rev = 0.0
            for d in range(day, max(_CXTB_HARVEST_DAYS) + 1):
                shops += pending.get(d, 0.0)
                inventory -= 1.0 + 6.0 * shops - _CXTB_DRAIN_SLACK
                if ours and d in _CXTB_HARVEST_DAYS:
                    inventory += _CXTB_OUR_UNITS
                k = theirs.get(d, 0.0)
                rev += k * _r37_market_price('TOMATO', int(round(inventory)))
                inventory += k
            out.append(rev)
        _CXTB_REPORT['tj_damage'] = round(out[0] - out[1])
        return max(0.0, out[0] - out[1])
    except Exception:
        return 0.0

"""


TS_LAYER = """

# ---------------------------------------------------------------------------
# sub 62 TS: the rivals' tomato tape.  Ladder clones on our own routes plant the day-11 SW
# block (13 tiles, every one of our 41 tapes has it) with tomatoes instead of strawberries
# when the town buys tomatoes; the rest of the tape is unchanged.  Route r + 1000 is tape r
# with that block's seed buys and plantings in TOMATO; the router switches to it at day 11
# hour 0 (before the block's first seed buy) when the gate holds.  Tomato stock is sold as
# it reaches the shed.
# ---------------------------------------------------------------------------
_TS_MIN_SHOPS = %(shops)d
_TS_FOLLOW = %(follow)r      # switch only once the rival plants day-11 tomatoes (mirror them)
_TS_OFF = 1000
_TS_REPORT = dict(ts_on=0, ts_routes=0, ts_sold=0, ts_errors=0)


def _ts_tape(tape):
    out = copy.deepcopy(tape)
    left = 13
    for s in range(264, 288):
        a = out[s] if s < len(out) and isinstance(out[s], dict) else None
        if not a:
            continue
        orders = []
        for o in a.get('market') or []:
            if o and o[0] == 'BUY_SEED' and len(o) > 2 and o[1] == 'STRAWBERRY' and left > 0:
                k = min(left, int(o[2])); left -= k
                orders.append(['BUY_SEED', 'TOMATO', k])
                if int(o[2]) > k:
                    orders.append(['BUY_SEED', 'STRAWBERRY', int(o[2]) - k])
            else:
                orders.append(o)
        a['market'] = orders
        for u in [a.get('farmer')] + list(a.get('hands') or []):
            if u and u[:2] == ['PLANT', 'STRAWBERRY']:
                u[1] = 'TOMATO'
    return out


for _ts_r in list(_IMPL.chassis.routes):
    if _ts_r < _TS_OFF:
        _IMPL.chassis.routes[_ts_r + _TS_OFF] = _ts_tape(_IMPL.chassis.routes[_ts_r])
        _TS_REPORT['ts_routes'] += 1
_TS_BASE_ROUTER = _IMPL.chassis.router


def _ts_decide(obs):
    shops = obs['town']['unlocked_shops']
    n = sum(s in ('PIZZA_SHOP', 'FARMERS_MARKET') for s in shops)
    return n >= _TS_MIN_SHOPS and obs['market']['prices'].get('TOMATO', 0) >= 60


def _ts_rival_tomatoes(obs):
    them = obs['farms'][1 - int(obs['player'])]
    return sum(1 for row in them['tiles'] for t in row
               if isinstance(t, dict) and t.get('crop') == 'TOMATO' and t.get('planted_day') == 11)


def _ts_router(observation, step, state):
    r = _TS_BASE_ROUTER(observation, step, state)
    try:
        if step < 264 or step >= 648:
            return r
        if _TS_FOLLOW:
            if not state.get('ts') and step < 276 and _ts_rival_tomatoes(observation) >= 1:
                state['ts'] = True
                _TS_REPORT['ts_on'] = step
        elif 'ts' not in state:
            state['ts'] = step == 264 and _ts_decide(observation)
            _TS_REPORT['ts_on'] = int(state['ts'])
        if state.get('ts') and (r + _TS_OFF) in _IMPL.chassis.routes:
            return r + _TS_OFF
    except Exception:
        _TS_REPORT['ts_errors'] += 1
    return r


_IMPL.chassis.router = _ts_router
_TS_V219_QUALIFIES = _v219_qualifies


def _v219_qualifies(obs, native):
    \"\"\"The day-18 tomato gate must not see our day-11 block: it dies on day 23, before V219's
    day 26-29 harvest.\"\"\"
    try:
        me = obs['farms'][obs['player']]
        if any(isinstance(t, dict) and t.get('crop') == 'TOMATO' and t.get('planted_day') == 11
               for row in me['tiles'] for t in row):
            obs = copy.deepcopy(obs)
            tiles = obs['farms'][obs['player']]['tiles']
            for y, row in enumerate(tiles):
                for x, t in enumerate(row):
                    if isinstance(t, dict) and t.get('crop') == 'TOMATO' and t.get('planted_day') == 11:
                        row[x] = None
    except Exception:
        _TS_REPORT['ts_errors'] += 1
    return _TS_V219_QUALIFIES(obs, native)
_TS_PARENT = agent


def agent(observation, configuration=None):
    action = _TS_PARENT(observation, configuration)
    try:
        if int(observation['step']) >= 19 * 24:
            stock = projected_shed(action, FarmView(observation)).get('TOMATO', 0)
            orders = action.setdefault('market', [])
            sold = sum(int(o[2]) for o in orders if o and o[0] == 'SELL' and len(o) > 2 and o[1] == 'TOMATO')
            if stock - sold > 0 and len(orders) < 10:
                orders.append(['SELL', 'TOMATO', stock - sold]); _TS_REPORT['ts_sold'] += stock - sold
    except Exception:
        _TS_REPORT['ts_errors'] += 1
    return action


agent.telemetry = _TS_REPORT
agent = globals().pop('agent')
"""


def build(name):
    parts = name.split('+')
    if len(parts) > 1:
        src = None
        for p in parts:
            src = patch(p, src)
        write(name, src)
        return
    write(name, patch(name, None))


def write(name, src):
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src)
    print('built', name)


def patch(name, src):
    src = src or open(BASE, encoding='utf-8').read()
    if name in ('ts', 'ts2', 'tf'):
        return src + TS_LAYER % dict(shops=1 if name == 'ts' else 2, follow=name == 'tf')
    if name == 'tj':
        assert src.count(TJ_OLD) == 1
        src = src.replace(TJ_OLD, TJ_NEW)
        k = src.index('def _cxtb_qualifies(')
        return src[:k] + TJ_FN.lstrip(chr(10)) + chr(10) + src[k:]
    i = src.index('def _v233_worker(obs,actor,targets):')
    j = src.index('def _v234_rescue', i)
    fn = src[i:j]
    assert fn.count(COLLECT) == 1 and fn.count(TASKS) == 1, name
    if name == 'nc':
        fn = fn.replace(COLLECT, '')
    elif name in ('dc', 'hf'):
        fn = fn.replace(COLLECT, COLLECT.replace("tile['fertilizer_available']", "tile['fertilizer_available'] and not inv.get('WOOL',0)"))
        if name == 'hf':
            fn = fn.replace(TASKS, HF)
    else:
        raise SystemExit('unknown variant ' + name)
    return src[:i] + fn + src[j:]


if __name__ == '__main__':
    for n in sys.argv[1:]:
        build(n)
