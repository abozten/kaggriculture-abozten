"""One game of farm.py (env switches apply) against a rival, with the reactor log and item cash.

    python submissions/submission_52/tools/smoke.py SEED RIVAL [seat]
"""
import contextlib, io, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'src'), HERE]
import e2e  # noqa: E402

seed, rival = int(sys.argv[1]), sys.argv[2]
seat = int(sys.argv[3]) if len(sys.argv) > 3 else 0
os.chdir(e2e.ROOT)
from kaggle_environments import make  # noqa: E402
t0 = time.time()
A, mod = e2e.load('sub52')
B, _ = e2e.load(rival)
env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
with contextlib.redirect_stdout(io.StringIO()):
    env.run([A, B] if seat == 0 else [B, A])
F = mod._FARMS[seat]
for d, ev in F.log.get('react', []):
    print(d, ev)
print('errors', len(F.log.get('errors', [])), (F.log.get('errors') or [''])[0][-300:])
farms = env.steps[-1][0].observation.farms
print('shops', list(env.steps[-1][0].observation.town['unlocked_shops']))
print('money', farms[seat]['money'], 'rival', farms[1 - seat]['money'], 'margin', farms[seat]['money'] - farms[1 - seat]['money'],
      'secs', round(time.time() - t0))
from collections import Counter  # noqa: E402
print('day money quads | tiles (end of day) | seeds shed')
for t in range(23, len(env.steps), 24):
    o = env.steps[t][0].observation
    f = o.farms[seat]
    c = Counter()
    for row in f['tiles']:
        for tl in row:
            k = 'E' if tl is None else 'L' if tl == 'LOCKED' else tl.get('crop') or tl.get('animal') or tl.get('kind')
            c[k] += 1
    pv = env.steps[t][seat].observation.private if hasattr(env.steps[t][seat].observation, 'private') else {}
    print(t // 24, f['money'], len(f['unlocked_quadrants']), dict(sorted(c.items())), dict(pv.get('seeds', {})) if pv else '',
          {k: v for k, v in (pv.get('shed', {}) if pv else {}).items() if v}, 'hands', len(f.get('hands') or []))
