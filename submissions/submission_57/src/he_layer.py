
# ===========================================================================
# HE layer (sub 57): herd economics. Own implementation.
#
# The tape buys the same herd in every world: 2 cows + 2 sheep on day 0, then
# 4-6 more cows or sheep on days 6-11, whatever shops the town has drawn.
# Wool has one buyer (YARN_STORE, 12/day); without it the town center takes
# 1/day and the mirror herds floor the book at $2 from about day 10 (3 of 4
# gauntlet worlds, submission_57/runs/labor1.jsonl). A sheep then eats $40 of
# wheat a day and takes 3-4 unit-turns of FEED/CARE/HARVEST for $3 of wool.
#
# Two switches, both off unless a variant sets them:
#   _HE_BUY_GATE  species whose BUY_ANIMAL (from _HE_BUY_DAY) is dropped while
#                 no unlocked shop demands its product.
#   _HE_RETIRE    {species: max price}: while no shop demands the product, the
#                 day is >= _HE_RETIRE_DAY and the book is at or below that
#                 price, FEED and CARE on that species become
#                 COLLECT_FERTILIZER / HARVEST / PASS, so the animal escapes
#                 after two unfed nights and stops eating wheat.
#                 _HE_RETIRE_ANY_SHOPS drops the no-shop condition.
# ===========================================================================
_HE_BUY_GATE = ()
_HE_BUY_DAY = 6
_HE_RETIRE = {}
_HE_RETIRE_DAY = 10
_HE_RETIRE_ANY_SHOPS = False   # True: retire on price alone, even with a demand shop open
_HE_DEMAND = {'SHEEP': ('YARN_STORE',), 'COW': ('PIZZA_SHOP', 'ICE_CREAM_SHOP', 'SMOOTHIE_SHOP'),
              'GOOSE': ('BAKERY', 'BRUNCH_SPOT')}
_HE_PRODUCT = {'SHEEP': 'WOOL', 'COW': 'MILK', 'GOOSE': 'EGG'}

_HE_PARENT = agent
del agent

_HE_REPORT = _HE_PARENT.telemetry if isinstance(getattr(_HE_PARENT, 'telemetry', None), dict) else {}
for _k in ('he_buys_dropped', 'he_feed_dropped', 'he_care_dropped', 'he_errors'):
    _HE_REPORT.setdefault(_k, 0)


def _he_no_demand(species, shops):
    return not any(s in shops for s in _HE_DEMAND[species])


def _he_retired(obs, day):
    if day < _HE_RETIRE_DAY:
        return set()
    shops = obs['town']['unlocked_shops']
    prices = obs['market']['prices']
    return {sp for sp, cap in _HE_RETIRE.items()
            if (_HE_RETIRE_ANY_SHOPS or _he_no_demand(sp, shops)) and int(prices.get(_HE_PRODUCT[sp], 0)) <= cap}


def agent(observation, configuration=None):
    action = _HE_PARENT(observation, configuration)
    try:
        step = int(observation.get('step', 0) or 0)
        day = step // 24
        player = int(observation['player'])
        shops = observation['town']['unlocked_shops']
        out = dict(action)
        if _HE_BUY_GATE and day >= _HE_BUY_DAY:
            market = []
            for o in action.get('market') or []:
                if (isinstance(o, (list, tuple)) and len(o) >= 2 and o[0] == 'BUY_ANIMAL'
                        and o[1] in _HE_BUY_GATE and _he_no_demand(o[1], shops)):
                    _HE_REPORT['he_buys_dropped'] += int(o[2]) if len(o) > 2 else 1
                    continue
                market.append(o)
            out['market'] = market
        retired = _he_retired(observation, day) if _HE_RETIRE else set()
        if retired:
            farm = observation['farms'][player]
            tiles = farm['tiles']
            pos = [farm['farmer']] + list(farm['hands'])
            cmds = [action.get('farmer') or ['PASS']] + list(action.get('hands') or [])
            new = []
            for i, c in enumerate(cmds):
                if c and c[0] in ('FEED', 'CARE') and i < len(pos):
                    x, y = pos[i]
                    t = tiles[y][x]
                    if isinstance(t, dict) and t.get('animal') in retired:
                        _HE_REPORT['he_feed_dropped' if c[0] == 'FEED' else 'he_care_dropped'] += 1
                        if t.get('fertilizer_available'):
                            c = ['COLLECT_FERTILIZER']
                        elif int(t.get('yield_units', 0) or 0) > 0:
                            c = ['HARVEST']
                        else:
                            c = ['PASS']
                new.append(c)
            out['farmer'] = new[0]
            out['hands'] = new[1:]
        return out
    except Exception:
        _HE_REPORT['he_errors'] += 1
        return action


agent.telemetry = _HE_REPORT
