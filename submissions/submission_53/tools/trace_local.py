"""Step trace of one local game for one seat: money, hands, market orders and (optionally) unit ops.

    python tools/trace_local.py A B SEED SEAT FROM TO [units]
"""
import os, pickle, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gauntlet_fast as G  # noqa: E402
import fastsim  # noqa: E402
from kaggle_environments.envs.kaggriculture import kaggriculture as K  # noqa: E402

A, B, SEED, SEAT, FR, TO = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
UNITS = len(sys.argv) > 7
agents = [G._agent(A), G._agent(B)]
state, env = fastsim.new_state(SEED, 720)
for step in range(1, min(TO + 1, 720)):
    acts = []
    for i, s in enumerate(state):
        obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
        s.action = agents[i](obs)
        acts.append(s.action)
    if step >= FR:
        f = state[0].observation.farms[SEAT]
        a = acts[SEAT]
        line = f't{step:3d} d{step//24} h{step%24:2d} ${f["money"]:6.0f} hands{len(f["hands"]):2d} {a.get("market")}'
        pv = state[SEAT].observation.private
        carried = sum(sum(v for v in inv.values() if v > 0) for inv in pv['inventories'])
        line += f'\n      shed {sum(pv["shed"].values())} {dict((a, b) for a, b in pv["shed"].items() if b)} carried {carried}'
        if UNITS:
            pos = [f['farmer']] + f['hands']
            line += '\n      ' + ' '.join(f'{tuple(p)}:{"/".join(map(str, u))}' for p, u in zip(pos, [a.get('farmer')] + list(a.get('hands') or [])))
        print(line)
    K.interpreter(state, env)
    state[0].observation.step = step
