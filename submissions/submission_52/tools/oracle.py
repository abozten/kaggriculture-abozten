"""Execution oracles: engine patches that remove one constraint for OUR seat only, so the paired
margin change (same CRN world, same agent) is the most that fixing that part of the executor can buy.

    oracle.install(env, seat, kinds)    # after make(), before run(); returns an undo function

kinds (combine freely):
  feed     every animal of ours that was not fed today is fed at end of day (wheat charged at market price + 2)
  care     every fed animal of ours is also cared for at end of day (free: care costs only labor)
  water    every plant of ours is watered at end of day (free: water costs only labor)
  fert     every ongoing crop of ours is fertilized for today (a third of the fertilizer price per plant-day)
  deliver  harvested goods except wheat go straight from the unit to the shed (sold by our agent that hour)
           variants: deliver@D (goods reach the shed D turns after the harvest), deliver#MELON/MILK (only these items)
  hire     our hires are free (the agent's hiring is unchanged: this is what hires cost us)
  loan     +$3,000 at step 1, repaid at the last step (value of early liquidity)
  autofeed / autofert   as feed / fert, but the inputs are charged as a debt settled at the last step
           (feed/fert charge cash at once, which starved day-0 cash and the whole plan: invalid)
Oracles only patch; the agent does not know about them, so its behaviour (and labor spent on the
removed chore) is unchanged except through state.
"""
import os

KINDS = ('feed', 'care', 'water', 'fert', 'deliver', 'hire', 'loan', 'autofeed', 'autofert')
_CUR = {}


def install(env, seat, kinds):
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    kinds = set(kinds)
    dlv = [k for k in kinds if k.startswith('deliver')]
    delay, only = 0, None
    for k in dlv:
        kinds.discard(k)
        kinds.add('deliver')
        rest = k[len('deliver'):]
        if '#' in rest:
            rest, items = rest.split('#', 1)
            only = set(items.split('/'))
        if rest.startswith('@'):
            delay = int(rest[1:])
    bad = kinds - set(KINDS)
    assert not bad, bad
    undo = []

    def patch(name, fn):
        orig = getattr(K, name)
        setattr(K, name, fn(orig))
        undo.append((name, orig))

    orig_interp = env.interpreter

    def interp(state, environment):
        obs0 = state[0].observation
        if getattr(obs0, 'farms', None):
            _CUR['farm'] = obs0.farms[seat]
            _CUR['private'] = state[seat].observation.private
            _CUR['market'] = obs0.market
            step = obs0.get('step', 0) if hasattr(obs0, 'get') else 0
            _CUR['step'] = step
            if _CUR.get('transit'):                 # deliver@D: goods in transit reach the shed when due
                shed = _CUR['private']['shed']
                keep = []
                for due, item, n in _CUR['transit']:
                    if due <= step:
                        take = min(n, max(0, 100 - sum(shed.values())))
                        if take > 0:
                            shed[item] = shed.get(item, 0) + take
                    else:
                        keep.append((due, item, n))
                _CUR['transit'] = keep
            if 'loan' in kinds:
                if step == 1:
                    _CUR['farm']['money'] += 3000
                if step == environment.configuration.episodeSteps - 2:
                    _CUR['farm']['money'] -= 3000
            if step == environment.configuration.episodeSteps - 2 and _CUR.get('debt'):
                _CUR['farm']['money'] -= int(round(_CUR.pop('debt')))
        return orig_interp(state, environment)
    env.interpreter = interp

    ours = lambda farm: farm is _CUR.get('farm')
    px = lambda item: _CUR['market']['prices'].get(item, 0)

    def charge(farm, amount, deferred):
        if deferred:
            _CUR['debt'] = _CUR.get('debt', 0.0) + amount
        else:
            farm['money'] -= amount

    if kinds & {'feed', 'care', 'autofeed'}:
        def refresh_animals(orig):
            def f(farm, day):
                if ours(farm):
                    for row in farm['tiles']:
                        for t in row:
                            if not (isinstance(t, dict) and 'animal' in t):
                                continue
                            if kinds & {'feed', 'autofeed'} and not t['fed_today']:
                                t['fed_today'] = True
                                charge(farm, px('WHEAT') + 2, 'autofeed' in kinds)
                            if 'care' in kinds and t['fed_today']:
                                t['cared_today'] = True
                return orig(farm, day)
            return f
        patch('_daily_refresh_animals', refresh_animals)

    if kinds & {'water', 'fert', 'autofert'}:
        def refresh_plants(orig):
            def f(farm, current_day, turns_per_day):
                if ours(farm):
                    for row in farm['tiles']:
                        for t in row:
                            if not (isinstance(t, dict) and t.get('kind') == 'PLANT'):
                                continue
                            if 'water' in kinds:
                                t['watered_today'] = True
                            if 'fert' in kinds and K.CROPS[t['crop']]['ongoing'] \
                                    and t.get('fertilized_until_day', -1) < current_day:
                                t['fertilized_until_day'] = current_day
                                farm['money'] -= px('FERTILIZER') / 3.0
                return orig(farm, current_day, turns_per_day)
            return f
        patch('_daily_refresh_plants', refresh_plants)

    if 'deliver' in kinds:
        def unit_action(orig):
            def f(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity=100):
                before = None
                if ours(farm) and isinstance(action, list) and action and action[0] == 'HARVEST':
                    before = dict(K._farmer_inventory(private, idx))
                r = orig(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity)
                if before is not None:
                    inv = K._farmer_inventory(private, idx)
                    shed = private['shed']
                    for item, n in list(inv.items()):
                        got = n - before.get(item, 0)
                        if got <= 0 or item == 'WHEAT' or (only is not None and item not in only):
                            continue
                        if delay:
                            _CUR.setdefault('transit', []).append((_CUR.get('step', 0) + delay, item, got))
                            inv[item] -= got
                            if inv[item] <= 0:
                                del inv[item]
                            continue
                        room = max(0, shed_capacity - sum(shed.values()))
                        take = min(got, room)
                        if take > 0:
                            shed[item] = shed.get(item, 0) + take
                            inv[item] -= take
                            if inv[item] <= 0:
                                del inv[item]
                return r
            return f
        patch('_apply_unit_action', unit_action)

    if 'hire' in kinds:
        def do_hire(orig):
            def f(farm, private, board_size, mult=K.FARM_HAND_COST_MULT):
                if not ours(farm):
                    return orig(farm, private, board_size, mult)
                m0, n0 = farm['money'], farm['hires_today']
                orig(farm, private, board_size, mult)
                if farm['hires_today'] > n0:
                    farm['money'] = m0
            return f
        patch('_do_hire', do_hire)

    def restore():
        for name, orig in reversed(undo):
            setattr(K, name, orig)
        env.interpreter = orig_interp
        _CUR.clear()
    return restore
