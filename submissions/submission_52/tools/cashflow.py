"""Days 0..D cash flow per seat: sales by item, product buys, and spend (hires, seeds, animals, land),
for a replay seat and for farm.py on the same plan/world (refplan setup).

    python submissions/submission_52/tools/cashflow.py REPLAY TEAM [D=11] [rival=cha22]
"""
import collections, contextlib, importlib, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_52/src'); sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52'); sys.path.insert(0, 'submissions/submission_53/tools')
sys.stdout.reconfigure(encoding='utf-8')
import refplan, anatomy
from tapeplan import plan_from_steps
from gauntlet52 import gauntlet as G
G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
from kaggle_environments import make
import kaggle_environments.envs.kaggriculture.kaggriculture as K

path, team = sys.argv[1], sys.argv[2]
D = int(sys.argv[3]) if len(sys.argv) > 3 else 11
rival = sys.argv[4] if len(sys.argv) > 4 else 'cha22'
r = json.load(open(path, encoding='utf-8'))
k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
st = r['steps']


DAILY = {}


def flow(steps, seat):
    mc, _ = anatomy.market_cash(steps)
    tag = len(DAILY) // 2
    DAILY[tag] = {key: mc[seat][key][0][:D + 1] for key in ('SELL:MELON', 'SELL:FERTILIZER', 'SELL:WOOL', 'SELL:MILK') if key in mc[seat]}
    DAILY[f'{tag}g'] = {kk: v[:D + 1] for kk, v in anatomy.seat(steps, seat)['gathered'].items() if kk in ('MELON', 'WOOL', 'MILK')}
    out = collections.Counter()
    for key, (u, c) in mc[seat].items():
        out[key] += round(sum(c[:D + 1]))
        out['u ' + key] += sum(u[:D + 1])
    hires = land = 0
    for t in range(1, min(len(steps), (D + 1) * 24)):
        f0, f1 = steps[t - 1][0]['observation']['farms'][seat], steps[t][0]['observation']['farms'][seat]
        if len(f1['unlocked_quadrants']) > len(f0['unlocked_quadrants']):
            land += (1000, 2000, 4000)[len(f0['unlocked_quadrants']) - 1]
        if f1.get('hires_today', 0) > f0.get('hires_today', 0) and t % 24:
            hires += sum(refplan_fib(n) for n in range(f0.get('hires_today', 0), f1['hires_today']))
    out['LAND'] = -land; out['HIRES'] = -hires
    out['money_end'] = steps[(D + 1) * 24][0]['observation']['farms'][seat]['money']
    return out


def refplan_fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


ref = flow(st, k)
refplan.force_shops(K, list(st[-1][0]['observation']['town']['unlocked_shops']))
import farm; importlib.reload(farm)
farm.PLAN = plan_from_steps(refplan._ns(st), seat=k)
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    G._CACHE.clear()
    env = make('kaggriculture', configuration={'seed': r['info']['seed'], 'episodeSteps': 720}, debug=False)
    env.run([farm.agent, G._agent(rival)])
ours = flow(json.loads(json.dumps(env.toJSON()))['steps'], 0)
print(f'days 0-{D} cash flow: {team} -> sub52 (same plan & world)')
for key in sorted(set(ref) | set(ours), key=lambda x: (x.startswith('u '), x)):
    if ref.get(key, 0) or ours.get(key, 0):
        print(f'   {key:24s} {ref.get(key, 0):9.0f} {ours.get(key, 0):9.0f}   d {ours.get(key, 0) - ref.get(key, 0):+9.0f}')
print('per-day units, days 0..D (ref / sub52):')
for key in ('SELL:MELON', 'SELL:FERTILIZER', 'SELL:WOOL', 'SELL:MILK'):
    print(f'   {key:18s} {DAILY[0].get(key)}')
    print(f'   {"":18s} {DAILY[1].get(key)}')
for key in ('MELON', 'WOOL', 'MILK'):
    print(f'   gathered {key:9s} {DAILY["0g"].get(key)}')
    print(f'   {"":18s} {DAILY["1g"].get(key)}')
