#!/usr/bin/env python3
"""Use the deeper reservation horizon only outside protected replay openings."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
BASE = ROOT / 'submissions' / 'submission_66' / 'build' / 'race48_guarded' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'race48_context' / 'main.py'

WRAPPER = r'''

# The pinned loss openings keep Sub65's 44-turn default. Other opening pairs
# use 48 turns; item eligibility remains controlled by the selector above.
_RACE48_CONTEXT_PARENT = agent
_RACE48_CONTEXT_BASELINE = {
    'BRUNCH_SPOT|SMOOTHIE_SHOP',
    'ICE_CREAM_SHOP|SMOOTHIE_SHOP',
    'ICE_CREAM_SHOP|ICE_CREAM_SHOP',
    'SMOOTHIE_SHOP|PIZZA_SHOP',
    'ICE_CREAM_SHOP|YARN_STORE',
}
def agent(observation, configuration=None):
    global V9_RACE_DEFAULT, V9_RACE_MAX
    try:
        shops = (_get(_get(observation, 'town', {}), 'unlocked_shops', []) or [])
        pair = '|'.join(shops[:2])
        V9_RACE_DEFAULT = 44 if pair in _RACE48_CONTEXT_BASELINE else 48
        V9_RACE_MAX = 48
    except Exception:
        V9_RACE_DEFAULT, V9_RACE_MAX = 44, 48
    return _RACE48_CONTEXT_PARENT(observation, configuration)
agent = globals().pop('agent')
'''

def main():
    src = BASE.read_text(encoding='utf-8-sig') + WRAPPER
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(src, encoding='utf-8')
    print(OUT)

if __name__ == '__main__':
    main()
