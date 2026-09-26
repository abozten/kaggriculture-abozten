"""Delivery timing: when premium goods are harvested, reach the shed and sell, for both seats of one CRN
game. Per item: units, mean harvest hour, mean shed-arrival hour (end-of-day drop = 24), mean sale
price, and hourly arrival histograms (days 10-28), to see where in the day each seat wins the race.

    python submissions/submission_52/tools/timing.py SPEC SEED [rival=sub58]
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
S = env.steps
res = {}
for seat in (0, 1):
    harv, arr, sold = (collections.defaultdict(list) for _ in range(3))
    hist = collections.defaultdict(lambda: [0] * 25)
    for t in range(1, len(S)):
        o0, o1 = S[t - 1][seat].observation, S[t][seat].observation
        hour = t - 1 - 24 * ((t - 1) // 24)
        day = (t - 1) // 24
        boundary = t % 24 == 0
        px = o0.market['prices']
        for k in ITEMS:
            p0 = sum(i.get(k, 0) for i in o0.private['inventories'])
            p1 = sum(i.get(k, 0) for i in o1.private['inventories'])
            s0, s1 = o0.private['shed'].get(k, 0), o1.private['shed'].get(k, 0)
            h = 24 if boundary else hour
            if p1 > p0 and not boundary:
                harv[k] += [hour] * (p1 - p0)
            if p1 < p0:
                arr[k] += [h] * (p0 - p1)
                if day >= 10:
                    hist[k][h] += p0 - p1
            into = max(0, p0 - p1)
            out = s0 + into - s1
            if out > 0:
                sold[k] += [px.get(k, 0)] * out
    res[seat] = (harv, arr, sold, hist)
m = lambda v: sum(v) / len(v) if v else float('nan')
print(f'seed {seed}  money', [S[-1][0].observation.farms[s]['money'] for s in (0, 1)])
print(f'{"item":10} {"seat":4} {"units":>5} {"harvH":>6} {"arrH":>6} {"sold":>5} {"px":>6} {"rev":>7}')
for k in ITEMS:
    for seat in (0, 1):
        harv, arr, sold, _ = res[seat]
        print(f'{k:10} {"us" if seat == 0 else "rvl":4} {len(harv[k]):5d} {m(harv[k]):6.1f} {m(arr[k]):6.1f} '
              f'{len(sold[k]):5d} {m(sold[k]):6.1f} {sum(sold[k]):7.0f}')
print('arrivals by hour, days 10+ (us / rvl):')
for k in ITEMS:
    for seat in (0, 1):
        h = res[seat][3][k]
        print(f'{k[:5]:5} {"us " if seat == 0 else "rvl"} ' + ' '.join(f'{x:3d}' for x in h))
