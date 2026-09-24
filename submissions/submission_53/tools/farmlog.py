"""Per-day farm anatomy of one game: land, hires, cash, tile use per quadrant, idle unit-turns.

    python tools/farmlog.py A B SEED [SEAT=0]

Prints, for the chosen seat, one row per day: money at the day start, quadrants, hires, empty /
crop / animal tiles per quadrant, and unit-turns spent on PASS or no-op moves (idle labour).
"""
import collections, os, pickle, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gauntlet_fast as G  # noqa: E402
import fastsim  # noqa: E402
from kaggle_environments.envs.kaggriculture import kaggriculture as K  # noqa: E402

A, B, SEED = sys.argv[1], sys.argv[2], int(sys.argv[3])
SEAT = int(sys.argv[4]) if len(sys.argv) > 4 else 0

from farmlog_common import census  # noqa: E402

agents = [G._agent(A), G._agent(B)]
state, env = fastsim.new_state(SEED, 720)
idle = collections.Counter(); ops = collections.Counter(); hires = collections.Counter()
buys = collections.defaultdict(collections.Counter)
rows = []
for step in range(1, 720):
    acts = []
    for i, s in enumerate(state):
        obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
        s.action = agents[i](obs)
        acts.append(s.action)
    o = state[0].observation
    day = (step - 1) // 24
    if (step - 1) % 24 == 0:
        f = o.farms[SEAT]
        rows.append((day, f['money'], ''.join(q[0] + q[1] for q in f['unlocked_quadrants']), census(f)))
    a = acts[SEAT]
    units = [a.get('farmer') or ['PASS']] + list(a.get('hands') or [])
    n_units = 1 + len(o.farms[SEAT]['hands'])
    for u in units[:n_units]:
        op = (u or ['PASS'])[0]
        ops[day] += 1
        if op == 'PASS':
            idle[day] += 1
    for od in a.get('market') or []:
        if od and od[0] == 'HIRE':
            hires[day] += 1
        elif od and od[0] in ('BUY_SEED', 'BUY_ANIMAL', 'BUY_LAND'):
            buys[day][(od[0][4:6] + ':' + (od[1][:3] if len(od) > 1 else ''))] += od[2] if len(od) > 2 else 1
    K.interpreter(state, env)
    state[0].observation.step = step
o = state[0].observation
print(f'{A} v {B} seed {SEED} seat {SEAT}: final {o.farms[0]["money"]:.0f} / {o.farms[1]["money"]:.0f}')
for day, money, qs, c in rows:
    qtxt = '  '.join(f'{q}:' + ','.join(f'{k}{v}' for k, v in sorted(c[q].items())) for q in ('NW', 'NE', 'SW', 'SE') if q in c)
    print(f'd{day:2d} ${money:7.0f} hires{hires[day]:3d} unit-turns{ops[day]:4d} pass{idle[day]:4d}  {dict(buys[day])}\n      {qtxt}')
