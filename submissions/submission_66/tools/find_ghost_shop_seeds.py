#!/usr/bin/env python3
"""Find local seeds whose day-6 shop pair matches the Ghost recovery context."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'submissions' / 'submission_53' / 'tools'))
sys.path.insert(0, str(ROOT / 'submissions' / 'submission_58' / 'tools'))
sys.path.insert(0, str(ROOT))
import fastsim
from kaggle_environments.envs.kaggriculture import kaggriculture as K
import rg
rg.crn_patch()


def shops_of(seed):
    state, env = fastsim.new_state(seed, 720)
    for step in range(1, 24 * 13 + 1):
        for player in state:
            player.action = {'farmer': ['PASS'], 'hands': [], 'market': []}
        K.interpreter(state, env)
        state[0].observation.step = step
    return list(state[0].observation.town['unlocked_shops'])


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 9930201
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    want = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    matches = []
    for seed in range(start, start + limit):
        shops = shops_of(seed)
        if shops[:2] == ['BRUNCH_SPOT', 'SMOOTHIE_SHOP']:
            matches.append({'seed': seed, 'shops': shops})
            print(json.dumps(matches[-1]), flush=True)
            if len(matches) >= want:
                break
    name = sys.argv[4] if len(sys.argv) > 4 else 'ghost_shop_seeds.json'
    out = ROOT / 'submissions' / 'submission_66' / 'runs' / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(matches, indent=2), encoding='utf-8')
    print(f'found {len(matches)} in seeds [{start},{seed}] -> {out}', flush=True)


if __name__ == '__main__':
    main()
