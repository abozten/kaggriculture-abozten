
# ===========================================================================
# CH layer (sub 55): courier hand. Own implementation.
#
# 2026-09-25 field study (submission_55): our tape carries harvested milk and
# wool 8-10 steps before it drops them, the clones share that schedule, and
# every lot ties. An engine-patched upper bound (our harvests go straight to
# the shed) is worth +$2.1k (wool) and +$1.1k (milk) margin per game against
# the public lineages, own money flat; a detour of the tape's own units cannot
# get it because the tape has no idle turns (src/dd_layer.py, +$105).
#
# This layer hires one extra hand at the day start, when the milk and wool
# waiting on the pastures are worth more than its hire cost (fib of the day's
# hire count: $89-610), walks it over the ready pastures (they ring the shed),
# HARVESTs them before the tape's units get there, and PLACEs the lot at the
# shed; the parent's sell logic sees the stock and sells it hours earlier.
# The tape's later HARVEST on an emptied pasture is a no-op.
#
# The parent never sees the courier: its observation drops the courier from
# hands and inventories and takes one off hires_today, so the layers that
# check "hands + my hires == expected" or budget hires by fib(hires_today)
# keep working. The courier's command is spliced back at its real index.
# Hands spawn on the least-occupied shed tile, so the courier steps off the
# shed tiles on turns when the parent hires.
#
# REFUTED 2026-09-25, paired vs nr4 (sub 54), 8 seeds x {cha22, herd_safe,
# pop_robust, v57} x 2 seats, seeds 9500001+ (n=64 each):
#   ch10  margin -$1,411 +- 108   own -$2,398   (rival -$987)
#   chS   margin -$1,545 +- 134   (+ strawberries)
#   ch16  margin -$1,792 +- 123   (more hires)
#   chT   margin   -$282 +-  93   (hire priced at fib(yesterday's parent hires))
#   chT6  margin   -$119 +-  65   (fewest hires)
# Worse with every extra hire. The hire's true cost is fib(the parent's TOTAL
# hires that day), since the parent's layers keep hiring until hour 6 and each
# later hire moves one Fibonacci step up: ~$377-987/day, not the $89-233 priced
# at hire time. The early delivery does cut the rival (~$1k/game) but the parent
# holds wool to its own schedule, so wool (the oracle's biggest item) never
# moved. Kept for the record; not in any shipped build.
# ===========================================================================
import copy as _ku_copy

_KU_ITEMS = ('MILK', 'WOOL')          # products the courier harvests
_KU_ANIMALS = {'COW': 'MILK', 'SHEEP': 'WOOL', 'GOOSE': 'EGG'}
_KU_VPU = 10.0            # $ of margin per unit delivered early (oracle: ~$10)
_KU_FIRST_DAY = 11        # cash is thin before the day-10 melon sale
_KU_LAST_DAY = 28         # the terminal planner owns day 29
_KU_HIRE_HOURS = (0, 3)
_KU_RESERVE = 3000        # cash that must remain after the hire
_KU_WORK_UNTIL = 20       # courier gives up harvesting after this hour
_KU_TRUE_COST = False     # price the hire at fib(parent's total hires yesterday) (hires after ours cost one step more)

_KU_PARENT = agent
del agent

_KU_REPORT = _KU_PARENT.telemetry if isinstance(getattr(_KU_PARENT, 'telemetry', None), dict) else {}
for _k in ('ku_hires', 'ku_hire_cost', 'ku_skipped_value', 'ku_skipped_cash', 'ku_harvest_units', 'ku_placed',
           'ku_lost_hire', 'ku_errors', 'ku_shed_dodges'):
    _KU_REPORT.setdefault(_k, 0)
_KU_STATES = {}
_KU_SHED = ((4, 4), (5, 4), (4, 5), (5, 5))


def _ku_fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ku_product(tile):
    if not isinstance(tile, dict) or tile.get('yield_units', 0) <= 0:
        return None
    if 'animal' in tile:
        return _KU_ANIMALS.get(tile['animal'])
    if tile.get('kind') == 'PLANT':
        return tile.get('crop')
    return None


def _ku_targets(tiles):
    out = []
    for y, row in enumerate(tiles):
        for x, t in enumerate(row):
            p = _ku_product(t)
            if p in _KU_ITEMS:
                out.append(((x, y), p, int(t['yield_units'])))
    return out


def _ku_step_toward(pos, tgt):
    (x, y), (tx, ty) = pos, tgt
    if tx > x:
        return ['EAST']
    if tx < x:
        return ['WEST']
    if ty > y:
        return ['SOUTH']
    if ty < y:
        return ['NORTH']
    return ['PASS']


def _ku_dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _ku_hidden_obs(observation, player, c):
    obs = dict(observation)
    farms = list(observation['farms'])
    f = dict(farms[player])
    f['hands'] = [h for k, h in enumerate(f['hands']) if k != c]
    f['hires_today'] = max(0, int(f.get('hires_today', 0) or 0) - 1)
    farms[player] = f
    obs['farms'] = farms
    priv = dict(observation['private'])
    inv = list(priv.get('inventories') or [])
    if c + 1 < len(inv):
        inv = inv[:c + 1] + inv[c + 2:]
    priv['inventories'] = inv
    obs['private'] = priv
    return obs


def _ku_courier_cmd(observation, player, c, parent_hires):
    farm = observation['farms'][player]
    pos = tuple(farm['hands'][c])
    inv = (observation['private'].get('inventories') or [{}] * (c + 2))[c + 1] or {}
    hour = int(observation['step']) % 24
    tile = farm['tiles'][pos[1]][pos[0]]
    carrying = [(it, int(n)) for it, n in inv.items() if it in _KU_ITEMS and int(n) > 0]
    targets = _ku_targets(farm['tiles']) if hour <= _KU_WORK_UNTIL else []
    on_shed = pos in _KU_SHED
    if _ku_product(tile) in _KU_ITEMS and hour <= _KU_WORK_UNTIL:
        cmd = ['HARVEST']
        _KU_REPORT['ku_harvest_units'] += int(tile['yield_units'])
    elif carrying and on_shed:
        it, n = carrying[0]
        cmd = ['PLACE', it, n]
        _KU_REPORT['ku_placed'] += n
    elif targets and (not carrying or min(_ku_dist(pos, t[0]) for t in targets) <= min(_ku_dist(pos, q) for q in _KU_SHED)):
        tgt = min(targets, key=lambda t: (_ku_dist(pos, t[0]), -t[2]))[0]
        cmd = _ku_step_toward(pos, tgt)
    elif carrying:
        shed = min(_KU_SHED, key=lambda q: (_ku_dist(pos, q), _KU_SHED.index(q)))
        cmd = _ku_step_toward(pos, shed)
    else:
        cmd = ['PASS']
    # a parent hire this turn spawns on the least-occupied shed tile: keep off the shed
    if parent_hires:
        dx = {'EAST': 1, 'WEST': -1}.get(cmd[0], 0); dy = {'SOUTH': 1, 'NORTH': -1}.get(cmd[0], 0)
        end = (pos[0] + dx, pos[1] + dy)
        if end in _KU_SHED:
            _KU_REPORT['ku_shed_dodges'] += 1
            for mv, (ex, ey) in (('NORTH', (0, -1)), ('SOUTH', (0, 1)), ('WEST', (-1, 0)), ('EAST', (1, 0))):
                nxt = (pos[0] + ex, pos[1] + ey)
                if 0 <= nxt[0] < 10 and 0 <= nxt[1] < 10 and nxt not in _KU_SHED:
                    cmd = [mv]
                    break
    return cmd


def agent(observation, configuration=None):
    action = None
    try:
        player = int(observation['player'])
        step = int(observation.get('step', 0) or 0)
        day, hour = step // 24, step % 24
        st = _KU_STATES.get(player)
        farm = observation['farms'][player]
        if st is None or st['day'] != day:
            prev = st['parent_hires'] if st is not None else None
            st = _KU_STATES[player] = {'day': day, 'courier': None, 'pending': None, 'tried': False, 'parent_hires': 0, 'prev_parent_hires': prev}
        st['parent_hires'] = max(st['parent_hires'], int(farm.get('hires_today', 0) or 0) - (1 if st['courier'] is not None else 0))
        # confirm a hire sent last turn: the courier is the hand at the recorded index
        if st['pending'] is not None:
            want_len, idx = st['pending']
            st['pending'] = None
            if len(farm['hands']) == want_len:
                st['courier'] = idx
            else:
                _KU_REPORT['ku_lost_hire'] += 1
        c = st['courier']
        if c is not None and c >= len(farm['hands']):
            c = st['courier'] = None
        obs = _ku_hidden_obs(observation, player, c) if c is not None else observation
        action = _KU_PARENT(obs, configuration)
        market = list(action.get('market') or [])
        parent_hires = sum(1 for o in market if isinstance(o, (list, tuple)) and o and o[0] == 'HIRE')
        if c is not None:
            hands = list(action.get('hands') or [])
            hands += [['PASS']] * max(0, len(farm['hands']) - 1 - len(hands))
            hands.insert(c, _ku_courier_cmd(observation, player, c, parent_hires))
            action = dict(action, hands=hands)
        elif (not st['tried'] and _KU_FIRST_DAY <= day <= _KU_LAST_DAY
              and _KU_HIRE_HOURS[0] <= hour <= _KU_HIRE_HOURS[1] and len(market) < 10):
            waiting = sum(n for _, _, n in _ku_targets(farm['tiles']))
            cost = _ku_fib(int(farm.get('hires_today', 0) or 0) + parent_hires)
            if _KU_TRUE_COST and st.get('prev_parent_hires') is not None:
                cost = max(cost, _ku_fib(st['prev_parent_hires']))
            if waiting * _KU_VPU < cost:
                st['tried'] = True
                _KU_REPORT['ku_skipped_value'] += 1
            elif float(farm['money']) < cost + _KU_RESERVE:
                _KU_REPORT['ku_skipped_cash'] += 1
            else:
                st['tried'] = True
                market.append(['HIRE'])
                action = dict(action, market=market)
                # hires settle in slot order, so ours lands after the parent's this turn
                st['pending'] = (len(farm['hands']) + parent_hires + 1, len(farm['hands']) + parent_hires)
                _KU_REPORT['ku_hires'] += 1
                _KU_REPORT['ku_hire_cost'] += cost
        return action
    except Exception:
        _KU_REPORT['ku_errors'] += 1
        return action if action is not None else _KU_PARENT(observation, configuration)


agent.telemetry = _KU_REPORT
