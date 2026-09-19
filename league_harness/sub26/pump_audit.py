"""Summarize public market behavior in replays, excluding hidden information."""
import json
import sys
from collections import Counter
from pathlib import Path

for episode in sys.argv[1:]:
    here = Path(__file__).resolve().parent
    root = here.parent.parent
    paths = (list((root / 'league_harness').glob(f'dl_sub26_*/episode-{episode}-replay.json')) +
             list(here.glob(f'dl_sub26_*/episode-{episode}-replay.json')) +
             list(here.parent.glob(f'dl_sub26_*/episode-{episode}-replay.json')))
    if not paths:
        print(f"No replay found for episode {episode}")
        continue
    replay = json.loads(paths[0].read_text())

    print('\nEPISODE', episode, replay['info'].get('TeamNames'))
    for seat in (0, 1):
        patterns = Counter()
        for step in range(360, min(710, len(replay['steps']) - 1)):
            action = replay['steps'][step + 1][seat].get('action') or {}
            orders = action.get('market', [])
            wheat = tuple((i, *c) for i, c in enumerate(orders) if len(c) > 2 and c[1] == 'WHEAT')
            if wheat:
                patterns[(step % 4, wheat)] += 1
        print('seat', seat, 'common wheat orders:', patterns.most_common(12))
    for step in (400, 401, 404, 405, 408, 409, 412, 413):
        print(step, [s.get('action', {}).get('market') for s in replay['steps'][step + 1]])
