#!/usr/bin/env python3
"""Build a state-gated Sub65 experiment without modifying either incumbent."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
BASE = ROOT / 'submissions' / 'submission_65' / 'dist' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'main.py'

GATE = r'''

# Sub66: only use the Sub65 Ghost route when the day-6 cash gap matches the
# recovered replay. On ordinary/even openings, fall back to the inherited
# Sub62 action chain and let its route selection stand.
_S66_FULL_PARENT = agent
_S66_GHOST_ACTIVE = {}
def agent(observation, configuration=None):
    try:
        step = int(observation.get('step', -1))
        shops = (_get(_get(observation, 'town', {}), 'unlocked_shops', []) or [])
        key = '|'.join(shops[:2])
        player = int(observation.get('player', 0))
        if step == 144 and key == 'BRUNCH_SPOT|SMOOTHIE_SHOP':
            farms = observation['farms']
            gap = float(farms[1-player]['money']) - float(farms[player]['money'])
            _S66_GHOST_ACTIVE[player] = gap <= -100
            if not _S66_GHOST_ACTIVE[player]:
                _S58_PAIRS.pop(key, None)
        if key == 'BRUNCH_SPOT|SMOOTHIE_SHOP' and not _S66_GHOST_ACTIVE.get(player, False):
            return _SUB64_PARENT(observation, configuration)
    except Exception:
        pass
    return _S66_FULL_PARENT(observation, configuration)
agent = globals().pop('agent')
'''


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(BASE.read_text(encoding='utf-8-sig') + GATE, encoding='utf-8')
    print(OUT)


if __name__ == '__main__':
    main()
