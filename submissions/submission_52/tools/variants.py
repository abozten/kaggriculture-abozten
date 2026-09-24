"""Sub 52 candidates: sub 50 dist/main.py plus overrides appended at the end.

Layers read module globals at call time, so a trailing redefinition changes them. A trailing
function definition would become Kaggle's last callable, so every variant re-binds `agent` last.

    python tools/variants.py [name ...]   # writes build/<name>/main.py (default: every variant)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "submission_50" / "dist" / "main.py"

# V219 (buy SE on day 18, ten tomatoes, hired crew) with its shop gate lowered to >= MIN_SHOPS
# PIZZA/FARMERS instances (native: 3).
V219_GATE = r'''
_V219_MIN_SHOPS = %d
_V219_MIN_MONEY = %d


def _v219_qualifies(obs, native):
    farm=obs['farms'][obs['player']]
    if len(farm['tiles']) != 10 or set(farm['unlocked_quadrants']) != {'NW','NE','SW'}:
        return False
    if farm['money'] < _V219_MIN_MONEY or obs['market']['prices']['TOMATO'] < CROP_MIN_PRICE:
        return False
    if sum(s in ('PIZZA_SHOP','FARMERS_MARKET') for s in obs['town']['unlocked_shops']) < _V219_MIN_SHOPS:
        return False
    if any(farm['tiles'][y][x] != 'LOCKED' for y in (5,6) for x in range(5,10)):
        return False
    if obs['private']['seeds'].get('TOMATO',0) or obs['private']['shed'].get('TOMATO',0):
        return False
    if any(isinstance(t,dict) and t.get('crop')=='TOMATO' for row in farm['tiles'] for t in row):
        return False
    for tape in _IMPL.chassis.routes.values():
        for a in tape[432:719]:
            if any(o and o[0]=='BUY_LAND' for o in a.get('market',[])):return False
            if any(c==['PLANT','TOMATO'] for c in [a.get('farmer')]+a.get('hands',[])):return False
    return True
'''

REBIND = "\n_SUB52_AGENT = agent\ndel agent\nagent = _SUB52_AGENT\n"

VARIANTS = {
    "v219_s0": V219_GATE % (0, 12000) + REBIND,
    "v219_s1": V219_GATE % (1, 12000) + REBIND,
}


def build(name, extra):
    code = BASE.read_text(encoding="utf-8").replace("\r\n", "\n")
    code += "\n\n# ---- Sub 52 variant %s ----\n%s" % (name, extra)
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
