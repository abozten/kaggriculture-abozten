
# ===========================================================================
# NR layer (sub 53 micro): night room. Own implementation.
#
# The end-of-day drop pushes every unit's inventory into the shed after the
# hour-23 market; anything past the 100-unit cap is destroyed. SHEDROOM (hours
# 21-23) already sells spare shed stock for room, but layers after it still add
# hour-23 BUY_PRODUCT orders (feed wheat, fertilizer), and on some days the
# units alone carry more than 100 items (sub 53 leak audit: ~6 units/game,
# 20+ in some shop worlds).
#
# At hour 23 this estimates the night total (shed after this step's market plus
# what the units carry after their actions). If it exceeds the cap it trims this
# step's BUY_PRODUCT orders (fertilizer, then wheat) and re-issues the trimmed
# quantity at the next step (hour 0), before any unit can pick it up.
# Paired vs sub 53 (224 games, 8 opponents): overflow 8.3 -> 3.2 units/game,
# margin +$167 +- 20, no win changed. The rest is units carrying > 100 items
# with nobody idle at the shed (DROP-and-sell there never fired: removed), and
# using idle units for CARE / COLLECT_FERTILIZER measured -$84 margin, and
# clipping SELL lots at the $1 floor -$179 margin (both removed).
# ===========================================================================
_NR_CAP = 100
_NR_MARGIN = 0
_NR_TRIM = ('FERTILIZER', 'WHEAT')
_NR_KEYS = ('nr_turns', 'nr_trimmed', 'nr_deferred', 'nr_errors')
_NR_STATE = {}


def _nr_carried(action, view, priv, farm):
    """Each unit's load after this step's actions (SHEDROOM's estimate)."""
    units = [action.get('farmer') or ['PASS']] + list(action.get('hands') or [])
    loads = []
    for i, pos in enumerate(view.positions):
        inv = priv['inventories'][i] if i < len(priv['inventories']) else {}
        held = sum(max(0, int(v)) for v in inv.values())
        cmd = units[i] if i < len(units) and units[i] else ['PASS']
        tile = farm['tiles'][pos[1]][pos[0]] if isinstance(pos, (list, tuple)) else None
        op = cmd[0]
        if op == 'DROP' and _shed_adjacent(pos, view.board):
            held = 0
        elif op == 'HARVEST' and isinstance(tile, dict):
            held += max(0, int(tile.get('yield_units', 0)))
        elif op == 'COLLECT_FERTILIZER' and isinstance(tile, dict) and tile.get('fertilizer_available'):
            held += 1
        elif op in ('FEED', 'FERTILIZE') and held > 0:
            held -= 1
        elif op == 'PICKUP' and len(cmd) >= 2 and _shed_adjacent(pos, view.board):
            held += max(1, int(cmd[2]) if len(cmd) >= 3 else 1)
        loads.append(held)
    return loads


def _nr_night(action, view, priv, farm):
    proj = dict(projected_shed(action, view))
    left = dict(proj)
    night = sum(max(0, int(v)) for v in proj.values())
    for o in action.get('market') or []:
        if len(o) >= 3 and o[0] == 'SELL':
            got = min(max(0, int(o[2])), max(0, int(left.get(o[1], 0))))
            left[o[1]] = left.get(o[1], 0) - got
            night -= got
        elif len(o) >= 3 and o[0] in ('BUY_PRODUCT', 'BUY_ANIMAL'):
            night += max(0, int(o[2]))
    return night + sum(_nr_carried(action, view, priv, farm))


_NR_PARENT = agent
del agent
# Counters live in the parent's telemetry dict, so agent.telemetry keeps reporting every layer.
_NR_REPORT = _NR_PARENT.telemetry if isinstance(getattr(_NR_PARENT, 'telemetry', None), dict) else {}
_NR_REPORT.update({k: 0 for k in _NR_KEYS})


def agent(observation, configuration=None):
    action = _NR_PARENT(observation, configuration)
    try:
        step = int(observation['step'])
        seat = int(observation['player'])
        if step == 0:
            for k in _NR_KEYS:
                _NR_REPORT[k] = 0
            _NR_STATE.clear()
        if not isinstance(action, dict):
            return action
        st = _NR_STATE.setdefault(seat, {'defer': {}, 'defer_step': -1})
        if st['defer'] and step >= st['defer_step']:
            market = [list(o) for o in (action.get('market') or [])]
            for item, q in st['defer'].items():
                for o in market:
                    if len(o) >= 3 and o[:2] == ['BUY_PRODUCT', item]:
                        o[2] = int(o[2]) + q
                        break
                else:
                    if len(market) < 10:
                        market.append(['BUY_PRODUCT', item, q])
                _NR_REPORT['nr_deferred'] += q
            action = dict(action); action['market'] = market
            st['defer'] = {}
        if step % 24 != 23 or step >= 717:
            return action
        farm = observation['farms'][seat]
        priv = observation['private']
        view = FarmView(observation)
        night = _nr_night(action, view, priv, farm)
        excess = night - _NR_CAP + _NR_MARGIN
        if excess <= 0:
            return action
        _NR_REPORT['nr_turns'] += 1
        action = dict(action)
        market = [list(o) for o in (action.get('market') or [])]
        for item in _NR_TRIM:
            for o in market:
                if excess > 0 and len(o) >= 3 and o[:2] == ['BUY_PRODUCT', item] and int(o[2]) > 0:
                    cut = min(int(o[2]), excess)
                    o[2] = int(o[2]) - cut
                    excess -= cut
                    st['defer'][item] = st['defer'].get(item, 0) + cut
                    _NR_REPORT['nr_trimmed'] += cut
        market = [o for o in market if not (len(o) >= 3 and o[0] == 'BUY_PRODUCT' and int(o[2]) <= 0)]
        if st['defer']:
            st['defer_step'] = step + 1
        action['market'] = market
    except Exception:
        _NR_REPORT['nr_errors'] += 1
    return action


agent.telemetry = _NR_REPORT
