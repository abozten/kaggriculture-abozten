
# ===========================================================================
# DD layer (sub 55): drop detour. Own implementation.
#
# 2026-09-25 field study (submission_55/tools): the top teams beat the same
# clone opponents by ~$22k/game in reproduced worlds; about $9k of that is the
# clone selling into books the top team has already taken. Our tape harvests
# milk, wool and strawberries hours before it delivers them (units carry the
# lot 8-10 steps on average while they do other chores), so the clone, which
# shares that schedule, ties us on every lot. An engine-patched upper bound
# (harvest goes straight to the shed, our seat only) is worth +$4.4k +- 0.2k
# margin against all five public lineages, own money flat: wool +$2.1k,
# strawberry +$1.6k, milk +$1.1k, eggs 0.
#
# Pastures ring the shed, so after a unit harvests a premium product and stands
# within _DD_DMAX steps of a shed-access tile, this layer walks it there, PLACEs
# the premium items (PLACE, not DROP: DROP would also bank the feed wheat the
# unit carries for later), and walks it back. The unit's own commands issued
# meanwhile are queued and replayed in order, never ahead of their tape time;
# queued PASSes are skipped to absorb the lag. A replayed DIG runs only on a
# weed (the parent's weed repair emits DIG for the tile the unit stood on).
# Queues are per day: units respawn at the day start, so leftovers are dropped
# (counted in dd_lost). No detours after _DD_LAST_STEP, so the terminal planner
# sees undisturbed units.
#
# MEASURED 2026-09-25 (not shipped):
#   ungated: -$29k margin in one game vs cha22. The tape units have no idle
#     turns, the lag never drains, and 154 real commands (feeds, watering, one
#     PLACE COW) were cut at day ends.
#   gated (tape PASS slack, day >= 12, tape units only): 6 seeds x 3 opponents
#     x 2 seats vs nr4: margin +$105 +- 85, own +$92 +- 49. dd1 = dd2 = dd1w, so
#     only wool/milk detours within 1 step survive the gate. The delivery value
#     is real (oracle +$4.4k) but the tape's labor is saturated: it needs a
#     labor plan that delivers as it goes (the top teams' closed-loop agents).
# ===========================================================================
from collections import deque as _dd_deque

_DD_ITEMS = ('WOOL', 'MILK', 'STRAWBERRY')
_DD_DMAX = 1              # max Manhattan steps to a shed-access tile
_DD_MAX_LAG = 4           # no new detour while the unit already lags this much
_DD_HOURS = (1, 20)       # detours start only in these hours (inclusive)
_DD_LAST_STEP = 640      # routes switch to the endgame tape at 648
_DD_MIN_UNITS = 1
_DD_SLACK_MARGIN = 2      # tape PASS turns left today must cover lag + detour + this
_DD_FIRST_DAY = 12        # herd placement (tape PLACE of animals) is over by then

_DD_PARENT = agent
del agent

_DD_REPORT = _DD_PARENT.telemetry if isinstance(getattr(_DD_PARENT, 'telemetry', None), dict) else {}
for _k in ('dd_detours', 'dd_placed', 'dd_lost', 'dd_dig_blocked', 'dd_errors', 'dd_lag_steps'):
    _DD_REPORT.setdefault(_k, 0)
_DD_STATES = {}
_DD_SHED = ((4, 4), (5, 4), (4, 5), (5, 5))


def _dd_path(a, b):
    (x, y), (tx, ty) = a, b
    return [['EAST']] * max(0, tx - x) + [['WEST']] * max(0, x - tx) + [['SOUTH']] * max(0, ty - y) + [['NORTH']] * max(0, y - ty)


def _dd_back(moves):
    inv = {'EAST': 'WEST', 'WEST': 'EAST', 'SOUTH': 'NORTH', 'NORTH': 'SOUTH'}
    return [[inv[m[0]]] for m in reversed(moves)]


def _dd_slack(player, unit, step):
    """PASS turns the unit's tape has left today after this step, or -1 when the unit is not a tape unit."""
    native = _IMPL.chassis.players.get(player) or {}
    tape = _IMPL.chassis.routes.get(native.get('route'))
    if not tape or step >= len(tape):
        return -1
    here = tape[step] if isinstance(tape[step], dict) else {}
    if unit > len(here.get('hands') or []):
        return -1
    end = min(len(tape), (step // 24 + 1) * 24)
    n = 0
    for t in range(step + 1, end):
        a = tape[t] if isinstance(tape[t], dict) else {}
        c = a.get('farmer') if unit == 0 else ((a.get('hands') or [])[unit - 1] if unit - 1 < len(a.get('hands') or []) else ['PASS'])
        if not c or c[0] == 'PASS':
            n += 1
    return n


def agent(observation, configuration=None):
    action = _DD_PARENT(observation, configuration)
    try:
        player = int(observation['player'])
        step = int(observation.get('step', 0) or 0)
        hour = step % 24
        day = step // 24
        st = _DD_STATES.get(player)
        if st is None or st['day'] != day:
            if st is not None:
                for q in st['queue'].values():
                    for c in q:
                        if c and c[0] != 'PASS':
                            _DD_REPORT['dd_lost'] += 1
                            k = 'dd_lost_' + str(c[0])
                            _DD_REPORT[k] = _DD_REPORT.get(k, 0) + 1
            st = _DD_STATES[player] = {'day': day, 'queue': {}, 'detour': {}}
        farm = observation['farms'][player]
        tiles = farm['tiles']
        positions = [tuple(farm['farmer'])] + [tuple(h) for h in farm['hands']]
        invs = observation['private'].get('inventories') or []
        cmds = [action.get('farmer') or ['PASS']] + list(action.get('hands') or [])
        cmds += [['PASS']] * (len(positions) - len(cmds))
        if (not any(st['queue'].values()) and not st['detour']
                and (step > _DD_LAST_STEP or not (_DD_HOURS[0] <= hour <= _DD_HOURS[1]))):
            return action
        out = []
        for i, pos in enumerate(positions):
            parent_cmd = list(cmds[i]) if cmds[i] else ['PASS']
            q = st['queue'].setdefault(i, _dd_deque())
            det = st['detour'].get(i)
            if det:
                q.append(parent_cmd)
                out.append(det.pop(0))
                if not det:
                    st['detour'].pop(i, None)
                _DD_REPORT['dd_lag_steps'] += 1
                continue
            if q:
                q.append(parent_cmd)
                c = q.popleft()
                while c and c[0] == 'PASS' and q:
                    c = q.popleft()
            else:
                c = parent_cmd
            # a replayed DIG only on a weed (the parent aimed it at the tile the unit stood on back then)
            if c is not parent_cmd and c and c[0] == 'DIG':
                tile = tiles[pos[1]][pos[0]]
                if not (isinstance(tile, dict) and tile.get('kind') == 'WEED'):
                    _DD_REPORT['dd_dig_blocked'] += 1
                    c = ['PASS']
            # start a detour?
            inv = invs[i] if i < len(invs) and isinstance(invs[i], dict) else {}
            carry = [(it, int(inv.get(it, 0))) for it in _DD_ITEMS if int(inv.get(it, 0)) >= _DD_MIN_UNITS]
            if (carry and step <= _DD_LAST_STEP and _DD_HOURS[0] <= hour <= _DD_HOURS[1] and len(q) < _DD_MAX_LAG
                    and not (c and c[0] in ('DROP', 'PLACE'))):
                target = min(_DD_SHED, key=lambda s: (abs(s[0] - pos[0]) + abs(s[1] - pos[1]), _DD_SHED.index(s)))
                d = abs(target[0] - pos[0]) + abs(target[1] - pos[1])
                go = _dd_path(pos, target)
                plan = go + [['PLACE', it, n] for it, n in carry] + _dd_back(go)
                if d <= _DD_DMAX and day >= _DD_FIRST_DAY and _dd_slack(player, i, step) >= len(q) + len(plan) + _DD_SLACK_MARGIN:
                    q.appendleft(c)
                    out.append(plan.pop(0))
                    if plan:
                        st['detour'][i] = plan
                    _DD_REPORT['dd_detours'] += 1
                    _DD_REPORT['dd_placed'] += sum(n for _, n in carry)
                    continue
            out.append(c)
        action = dict(action)
        action['farmer'] = out[0]
        action['hands'] = out[1:]
    except Exception:
        _DD_REPORT['dd_errors'] += 1
    return action


agent.telemetry = _DD_REPORT
