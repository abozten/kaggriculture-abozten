
# ===========================================================================
# SP layer (sub 57): shed-pass delivery. Own implementation.
#
# Our tape carries premium harvests for hours and the mirror clones carry the
# same lots on the same schedule, so every lot ties at the next sale. An
# engine-patched bound (submission_57/tools/oracle_shed.py, o3: a unit that
# stands on a shed tile banks its carried milk/wool/strawberry/eggs for free)
# is worth +$548 +- 64 margin vs sub 54 (n=48, all four lineages): 100-130
# milk and ~77 strawberry units per game are carried across a shed tile
# (mostly a PICKUP stop) about 6 steps before they reach the shed.
#
# The real PLACE costs the unit one turn. The unit's later commands are queued
# and replayed in order; the lag is absorbed by queued PASSes and by commands
# that are certain no-ops when they come up (chassis _is_noop: WATER on a
# watered tile, HARVEST of an empty tile, CARE/FEED already done...). Moves are
# never skipped, so the unit's path stays the tape's path.
#
#   _SP_GATE = 'slack'  new event only when the unit's tape still has more
#                       PASS turns today than the current lag
#   _SP_GATE = 'cap'    at most _SP_MAX_PER_DAY events per unit-day; an
#                       unabsorbed lag drops the unit's last command(s) of the day
# ===========================================================================
from collections import deque as _sp_deque

_SP_ITEMS = ('MILK', 'WOOL', 'STRAWBERRY', 'EGG')
_SP_FIRST_DAY = 8
_SP_LAST_HOUR = 21        # later arrivals gain nothing on the night drop
_SP_LAST_STEP = 640       # the endgame tape takes over at 648
_SP_GATE = 'slack'
_SP_MAX_PER_DAY = 1
_SP_MAX_LAG = 1
_SP_MIN_VALUE = 0         # skip an event worth less than this ($, book price x units)
_SP_KEEP = ('WHEAT', 'FERTILIZER', 'GOOSE', 'COW', 'SHEEP')   # a DROP would bank what the unit still needs

_SP_PARENT = agent
del agent

_SP_REPORT = _SP_PARENT.telemetry if isinstance(getattr(_SP_PARENT, 'telemetry', None), dict) else {}
for _k in ('sp_events', 'sp_units', 'sp_absorbed_pass', 'sp_absorbed_noop', 'sp_lost', 'sp_errors', 'sp_dig_blocked'):
    _SP_REPORT.setdefault(_k, 0)
_SP_STATES = {}
_SP_SHED = ((4, 4), (5, 4), (4, 5), (5, 5))


def _sp_tape_passes(player, unit, step):
    """PASS turns the unit's native tape has left today after this step (-1: not a tape unit)."""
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
        hs = a.get('hands') or []
        c = a.get('farmer') if unit == 0 else (hs[unit - 1] if unit - 1 < len(hs) else ['PASS'])
        if not c or c[0] == 'PASS':
            n += 1
    return n


def _sp_skippable(c, tile, inv, seeds, pos):
    if not c or c[0] == 'PASS':
        return 'pass'
    if c[0] in MOVES:
        return None
    try:
        return 'noop' if _is_noop(c, tile, inv, seeds, pos, 10) else None
    except Exception:
        return None


def agent(observation, configuration=None):
    action = _SP_PARENT(observation, configuration)
    try:
        player = int(observation['player'])
        step = int(observation.get('step', 0) or 0)
        day, hour = step // 24, step % 24
        st = _SP_STATES.get(player)
        if st is None or st['day'] != day or step <= st['step']:
            if st is not None and st['day'] != day:
                for q in st['queue'].values():
                    _SP_REPORT['sp_lost'] += sum(1 for c in q if c and c[0] != 'PASS')
            st = _SP_STATES[player] = {'day': day, 'step': step, 'queue': {}, 'events': {}}
        st['step'] = step
        if step > _SP_LAST_STEP + 24 and not any(st['queue'].values()):
            return action
        farm = observation['farms'][player]
        tiles = farm['tiles']
        priv = observation['private']
        invs = priv.get('inventories') or []
        seeds = priv.get('seeds') or {}
        prices = observation['market']['prices']
        positions = [tuple(farm['farmer'])] + [tuple(h) for h in farm['hands']]
        cmds = [action.get('farmer') or ['PASS']] + list(action.get('hands') or [])
        cmds += [['PASS']] * (len(positions) - len(cmds))
        out = []
        for i, pos in enumerate(positions):
            parent_cmd = list(cmds[i]) if cmds[i] else ['PASS']
            q = st['queue'].setdefault(i, _sp_deque())
            tile = tiles[pos[1]][pos[0]]
            inv = invs[i] if i < len(invs) and isinstance(invs[i], dict) else {}
            if q:
                q.append(parent_cmd)
                c = q.popleft()
                while q:
                    why = _sp_skippable(c, tile, inv, seeds, pos)
                    if why is None:
                        break
                    _SP_REPORT['sp_absorbed_' + why] += 1
                    c = q.popleft()
                # a replayed DIG only on a weed (weed repair aims it at the tile the unit stood on then)
                if c and c[0] == 'DIG' and not (isinstance(tile, dict) and tile.get('kind') == 'WEED'):
                    _SP_REPORT['sp_dig_blocked'] += 1
                    c = ['PASS']
            else:
                c = parent_cmd
            # new event: on a shed tile, carrying premium goods
            carry = [(it, int(inv.get(it, 0))) for it in _SP_ITEMS if int(inv.get(it, 0)) > 0]
            if (carry and pos in _SP_SHED and day >= _SP_FIRST_DAY and hour <= _SP_LAST_HOUR
                    and step <= _SP_LAST_STEP and len(q) < _SP_MAX_LAG
                    and not (c and c[0] in ('DROP', 'PLACE'))):
                ok = True
                if _SP_GATE == 'slack':
                    ok = _sp_tape_passes(player, i, step) > len(q)
                elif _SP_GATE == 'cap':
                    ok = st['events'].get(i, 0) < _SP_MAX_PER_DAY
                value = sum(n * float(prices.get(it, 0) or 0) for it, n in carry)
                if ok and value >= _SP_MIN_VALUE:
                    if not any(int(inv.get(k, 0)) > 0 for k in _SP_KEEP):
                        new = ['DROP']
                        _SP_REPORT['sp_units'] += sum(int(n) for n in inv.values())
                    else:
                        it, n = max(carry, key=lambda x: x[1] * float(prices.get(x[0], 0) or 0))
                        new = ['PLACE', it, n]
                        _SP_REPORT['sp_units'] += n
                    q.appendleft(c)
                    c = new
                    st['events'][i] = st['events'].get(i, 0) + 1
                    _SP_REPORT['sp_events'] += 1
            out.append(c)
        action = dict(action)
        action['farmer'] = out[0]
        action['hands'] = out[1:]
    except Exception:
        _SP_REPORT['sp_errors'] += 1
    return action


agent.telemetry = _SP_REPORT
