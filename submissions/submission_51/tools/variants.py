"""Sub 51 candidates: sub 50 dist/main.py plus module-level overrides appended at the end.

The layers read their constants as globals at call time, so a trailing assignment changes them.
Kaggle runs the last *callable*; the overrides are plain values, so `agent` stays last.

    python tools/variants.py [name ...]   # writes build/<name>/main.py (default: every variant)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "submission_50" / "dist" / "main.py"

PACE = r'''
# Sub 51 PACE layer: sell premium goods in lots of at most _PACE_K per turn (DSM sells ~2/turn,
# we sold lots of 6+). Deferred units form a backlog, re-offered each turn; released in full when
# older than _PACE_AGE turns, when the shed is near capacity, or from the liquidation route (648).
_PACE_ITEMS = ('STRAWBERRY', 'MILK', 'WOOL', 'MELON', 'TOMATO')
_PACE_K = 3
_PACE_AGE = 12
_PACE_FROM, _PACE_TO = 240, 648
_PACE_SHED = 88
_PACE_STATE = {}
_PACE_REPORT = {'pace_cut': 0, 'pace_resend': 0, 'pace_release': 0, 'pace_errors': 0}
_PACE_PARENT = agent
del agent


def _pace_apply(obs, action, st):
    step = int(obs['step'])
    market = [list(o) for o in (action.get('market') or [])]
    stock = projected_shed(action, FarmView(obs))
    full = sum(max(0, int(v)) for v in stock.values()) >= _PACE_SHED
    for item in _PACE_ITEMS:
        idx = [i for i, o in enumerate(market) if len(o) >= 3 and o[0] == 'SELL' and o[1] == item]
        req = sum(max(0, int(market[i][2])) for i in idx)
        back = min(st['back'].get(item, 0), max(0, int(stock.get(item, 0)) - req))
        want = req + back
        if want <= 0:
            st['back'][item] = 0
            continue
        release = (full or step >= _PACE_TO or step < _PACE_FROM
                   or (back > 0 and step - st['since'].get(item, step) >= _PACE_AGE))
        send = want if release else min(want, _PACE_K)
        if release and back > 0:
            _PACE_REPORT['pace_release'] += 1
        if idx:
            market[idx[0]][2] = send
            for i in reversed(idx[1:]):
                del market[i]
            if send < req:
                _PACE_REPORT['pace_cut'] += 1
        elif len(market) < 10:
            market.insert(0, ['SELL', item, send])
            _PACE_REPORT['pace_resend'] += 1
        else:
            send = 0
        left = want - send
        if left > 0 and st['back'].get(item, 0) <= 0:
            st['since'][item] = step
        st['back'][item] = left
    action = dict(action)
    action['market'] = market
    return action


def agent(observation, configuration=None):
    action = _PACE_PARENT(observation, configuration)
    try:
        seat = int(observation['player'])
        step = int(observation['step'])
        st = _PACE_STATE.get(seat)
        if st is None or step <= st['step']:
            st = _PACE_STATE[seat] = {'step': -1, 'back': {}, 'since': {}}
        st['step'] = step
        if isinstance(action, dict) and step >= _PACE_FROM:
            action = _pace_apply(observation, action, st)
    except Exception:
        _PACE_REPORT['pace_errors'] += 1
    return action


agent.telemetry = _PACE_REPORT
'''

VARIANTS = {
    # cow->goose swap at the day-6 cow purchase without the shop rule (EV gate only)
    "cs_free": "_CS_SHOP_RULE = None\n",
    # same, and take the swap whenever geese are worth at least as much as cows
    "cs_any": "_CS_SHOP_RULE = None\n_CS_MIN_GAIN = 0.0\n_CS_RATIO = 1.0\n",
    # never swap the tape's geese for cows/sheep at the day-8..15 goose purchase
    "hd2_off": "_HD2_OPTIONS = ()\n",
    # always take the day-8..15 goose->cow/sheep swap (supply-increase probe)
    "hd2_force": "_HD2_MIN_GAIN = -1e9\n_HD2_RATIO = -1e9\n",
    # premium sales paced to 3 / 5 units per turn
    "pace3": PACE,
    "pace5": PACE.replace("_PACE_K = 3", "_PACE_K = 5"),
}


def build(name, extra):
    code = BASE.read_text(encoding="utf-8").replace("\r\n", "\n")
    code += "\n\n# ---- Sub 51 variant %s ----\n%s" % (name, extra)
    out = ROOT / "build" / name / "main.py"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(code, encoding="utf-8")
    from kaggle_environments.agent import get_last_callable
    fn = get_last_callable(code, path=str(out))
    assert fn.__name__ == "agent", fn
    return out


if __name__ == "__main__":
    import sys
    for n in (sys.argv[1:] or VARIANTS):
        print(n, build(n, VARIANTS[n]))
