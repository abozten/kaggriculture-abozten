"""Labor anatomy of one CRN game, both seats: unit-turns, ops by type, moves, idle, invalid ops (no state
change is not detectable, so 'ops' are issued ops), hires and their fib cost, per phase of the season.

    python submissions/submission_52/tools/labor.py SPEC SEED [rival=sub58]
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
S = env.steps
MOVES = {'NORTH', 'SOUTH', 'EAST', 'WEST'}
PHASES = ((0, 6), (6, 12), (12, 18), (18, 24), (24, 30))
fib = lambda n: [1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987, 1597][n]
print(f'seed {seed} money', [S[-1][0].observation.farms[s]['money'] for s in (0, 1)])
for seat in (0, 1):
    ph = [collections.Counter() for _ in PHASES]
    for t in range(1, len(S)):
        day = (t - 1) // 24
        pi = next(i for i, (a, b) in enumerate(PHASES) if a <= day < b)
        act = S[t][seat].action or {}
        ops = [act.get('farmer')] + list(act.get('hands') or [])
        for o in ops:
            if not o:
                ph[pi]['none'] += 1
                continue
            op = o[0]
            ph[pi]['unit'] += 1
            ph[pi]['move' if op in MOVES else 'pass' if op == 'PASS' else op] += 1
        if t % 24 == 23:
            n = S[t][seat].observation.farms[seat].get('hires_today', 0)
            ph[pi]['hires'] += n
            ph[pi]['hire$'] += sum(fib(i) for i in range(n))
    print('== us' if seat == 0 else '== rival')
    keys = ['unit', 'move', 'pass', 'none', 'HARVEST', 'WATER', 'FEED', 'CARE', 'FERTILIZE', 'COLLECT_FERTILIZER',
            'PLANT', 'DIG', 'PICKUP', 'PLACE', 'DROP', 'BUILD_COOP', 'BUILD_PASTURE', 'hires', 'hire$']
    print(f'{"days":8}' + ''.join(f'{k[:8]:>9}' for k in keys))
    tot = collections.Counter()
    for (a, b), c in zip(PHASES, ph):
        tot.update(c)
        print(f'{a:2d}-{b:2d}   ' + ''.join(f'{c[k]:9d}' for k in keys))
    print(f'{"total":8}' + ''.join(f'{tot[k]:9d}' for k in keys))
    work = tot['unit'] - tot['move'] - tot['pass']
    print(f'ops/unit-turn {work / max(1, tot["unit"]):.3f}  move share {tot["move"] / max(1, tot["unit"]):.3f}')
