
# ===========================================================================
# SO layer (sub 54): SELL slot order. Own implementation.
#
# The engine settles market orders slot by slot in lockstep: both players'
# order 0 (unit by unit, alternating), then both players' order 1, and so on.
# When both seats sell the same item in one turn, whoever has it in the earlier
# slot sells its whole lot first, at the higher price. The parent orders its
# premium SELLs arbitrarily (e.g. [SELL WOOL 3, SELL MILK 6] while cha22 sends
# [SELL MILK 6]: its milk clears in slot 0 and ours then sells into the book it
# just pushed down). On the sub 53 ladder (114 replays) the rival held the
# earlier slot on 243 contested milk turns vs our 88, strawberry 332 vs 192.
#
# This layer only permutes the slots our premium SELLs already occupy, so
# which units sell and when is unchanged, and wheat-pump / fertilizer / hire
# orders keep their slots. 'static' puts milk, then strawberry, then wool first;
# 'rival' scores each lot by the loss if the rival sold first (the px layer's
# rival hidden stock x our lot x the book's price slope) and sorts by it.
#
# REFUTED 2026-09-25, paired vs nr4:
#   ladder worlds (63 x 2 seats): so_s -$211 +- 52 margin, so_r -$191 +- 34
#   gauntlet seeds 9200001+ (192): so_s -$246 +- 35, so_r -$229 +- 22
# Same-slot ties outnumber contested-slot turns ~8:1 (milk 2687 vs 331): the
# rival lineages lay out their SELLs like the parent does, so ties split lots
# unit by unit. Promoting one item turns the demoted items' ties into losses.
# Kept for the record; not in any shipped build.
# ===========================================================================
_SO_ITEMS = ('MILK', 'STRAWBERRY', 'WOOL', 'TOMATO', 'CARROT', 'EGG', 'MELON')
_SO_STATIC = {'MILK': 0, 'STRAWBERRY': 1, 'WOOL': 2, 'TOMATO': 3, 'CARROT': 4, 'EGG': 5, 'MELON': 6}
_SO_MODE = 'rival'        # 'static' | 'rival' | 'off'
_SO_RIVAL_CAP = 12        # rival units that can land in the one slot before ours


_SO_PARENT = agent
del agent

_SO_REPORT = _SO_PARENT.telemetry if isinstance(getattr(_SO_PARENT, 'telemetry', None), dict) else {}
for _k in ('so_turns', 'so_moves', 'so_errors'):
    _SO_REPORT.setdefault(_k, 0)


def _so_score(observation, order):
    item, q = order[1], max(0, int(order[2]))
    if _SO_MODE != 'rival':
        return (_SO_STATIC.get(item, 9),)
    st = _PX_STATES.get(int(observation['player'])) or {}
    rival = min(_SO_RIVAL_CAP, st.get('rstock', {}).get(item, 0))
    inv = int(observation['market']['inventory'][item])
    curve = _px_curve(item, observation['market'].get('params'))
    slope = max(0, _px_price(curve, inv) - _px_price(curve, inv + 1))
    # loss on our lot if the rival's `rival` units clear first, ~ slope per unit per unit
    return (-rival * q * slope, _SO_STATIC.get(item, 9))


def agent(observation, configuration=None):
    action = _SO_PARENT(observation, configuration)
    if _SO_MODE == 'off':
        return action
    try:
        market = action.get('market') or []
        pos = [i for i, o in enumerate(market)
               if isinstance(o, (list, tuple)) and len(o) >= 3 and o[0] == 'SELL' and o[1] in _SO_ITEMS and int(o[2]) > 0]
        if len({market[i][1] for i in pos}) < 2:
            return action
        _SO_REPORT['so_turns'] += 1
        lots = sorted((market[i] for i in pos), key=lambda o: _so_score(observation, o))
        new = list(market)
        for i, o in zip(pos, lots):
            if new[i] is not o:
                _SO_REPORT['so_moves'] += 1
            new[i] = o
        action = dict(action, market=new)
    except Exception:
        _SO_REPORT['so_errors'] += 1
    return action


agent.telemetry = _SO_REPORT
