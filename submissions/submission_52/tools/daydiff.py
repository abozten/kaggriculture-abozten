"""Day-by-day diff of two farm.py variants in the same CRN world (same seed, seat, rival): our money,
the rival's money, hires, herd, premium tiles, weeds, unfed animals at end of day, shed stock.

    python submissions/submission_52/tools/daydiff.py SPEC_A SPEC_B SEED SEAT [rival=sub58]
"""
import contextlib, io, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'src'), HERE, os.path.join(HERE, '..', '..', 'submission_58', 'tools')]
import e2e, rg  # noqa: E402
os.chdir(e2e.ROOT)
rg.crn_patch()
from kaggle_environments import make  # noqa: E402
sa, sb, seed, seat = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
rival = sys.argv[5] if len(sys.argv) > 5 else 'sub58'


def run(spec):
    A, mod = e2e.load(spec)
    B, _ = e2e.load(rival)
    env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
    with contextlib.redirect_stdout(io.StringIO()):
        env.run([A, B] if seat == 0 else [B, A])
    out = []
    for d in range(30):
        t = min(d * 24 + 23, len(env.steps) - 1)
        o = env.steps[t][seat].observation
        f = o.farms[seat]
        c = collections.Counter()
        unfed = 0
        for row in f['tiles']:
            for tl in row:
                if isinstance(tl, dict):
                    k = tl.get('animal') or tl.get('crop') or tl.get('kind')
                    c[k[:2]] += 1
                    if tl.get('animal') and not tl.get('fed_today'):
                        unfed += 1
        shed = sum(v for k, v in o.private['shed'].items())
        out.append((f['money'], o.farms[1 - seat]['money'], f.get('hires_today', 0), unfed, shed,
                    ' '.join(f'{k}{v}' for k, v in sorted(c.items()))))
    return out, mod._FARMS[seat].log


ra, la = run(sa)
rb, lb = run(sb)
print('errors', len(la.get('errors', [])), len(lb.get('errors', [])), (lb.get('errors') or [''])[0][-300:])
print('day | A: money rival hires unfed shed | B: money rival hires unfed shed | B tiles')
for d, (a, b) in enumerate(zip(ra, rb)):
    print(f'{d:2d} | {a[0]:7.0f} {a[1]:7.0f} {a[2]:2d} {a[3]:2d} {a[4]:3d} | {b[0]:7.0f} {b[1]:7.0f} {b[2]:2d} {b[3]:2d} {b[4]:3d} | A {a[5]}\n{"":64}B {b[5]}')
