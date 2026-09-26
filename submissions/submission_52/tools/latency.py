"""Pocket latency: mean turns a harvested premium unit rides in unit pockets before reaching the shed,
for both seats of one CRN game (Σ_t units in pockets / units that entered pockets, per item).

    python submissions/submission_52/tools/latency.py SPEC SEED [rival=sub58]
"""
import contextlib, io, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'src'), HERE, os.path.join(HERE, '..', '..', 'submission_58', 'tools')]
import e2e, rg  # noqa: E402
os.chdir(e2e.ROOT)
rg.crn_patch()
from kaggle_environments import make  # noqa: E402
spec, seed = sys.argv[1], int(sys.argv[2])
rival = sys.argv[3] if len(sys.argv) > 3 else 'sub58'
A, mod = e2e.load(spec)
B, _ = e2e.load(rival)
env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
with contextlib.redirect_stdout(io.StringIO()):
    env.run([A, B])
ITEMS = ('STRAWBERRY', 'MELON', 'MILK', 'WOOL', 'EGG', 'TOMATO', 'CARROT')
for seat in (0, 1):
    held, entered = collections.Counter(), collections.Counter()
    prev = collections.Counter()
    for t in range(1, len(env.steps)):
        pv = env.steps[t][seat].observation.private
        cur = collections.Counter()
        for inv in pv['inventories']:
            for k, n in inv.items():
                if k in ITEMS:
                    cur[k] += n
        for k in ITEMS:
            held[k] += cur[k]
            if cur[k] > prev[k] and t % 24 != 0:
                entered[k] += cur[k] - prev[k]
        prev = cur
    print('us ' if seat == 0 else 'rvl', '  '.join(f'{k[:5]} {held[k] / max(1, entered[k]):4.1f}t/{entered[k]}u' for k in ITEMS))
print('money', [env.steps[-1][0].observation.farms[s]['money'] for s in (0, 1)])
SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
sd = lambda x, y: min(abs(x - a) + abs(y - b) for a, b in SHED)
for d in (6, 12, 18):
    for seat in (0, 1):
        f = env.steps[d * 24 + 22][0].observation.farms[seat]
        acc = collections.defaultdict(list)
        for y, row in enumerate(f['tiles']):
            for x, tl in enumerate(row):
                if isinstance(tl, dict):
                    acc[tl.get('crop') or tl.get('animal') or tl.get('kind')].append(sd(x, y))
        print(f'day {d}', 'us ' if seat == 0 else 'rvl', ', '.join(f'{k} {sum(v) / len(v):.1f}/{len(v)}' for k, v in sorted(acc.items())))
