"""First step where two agents (same seat, same opp, same seed) produce different actions/money.
    python firstdiff.py SEED SEAT AGENT_A AGENT_B OPP"""
import sys, pickle, json, contextlib, io
sys.path.insert(0, '.'); sys.path.insert(0, 'submissions/submission_53/tools')
import fastsim, gauntlet_fast
from kaggle_environments.envs.kaggriculture import kaggriculture as K
seed, seat = int(sys.argv[1]), int(sys.argv[2])
def run(name):
    with contextlib.redirect_stdout(io.StringIO()):
        ag = gauntlet_fast._agent(name); opp = gauntlet_fast._agent(sys.argv[5])
        state, env = fastsim.new_state(seed, 720)
        log = []
        for step in range(1, 720):
            acts = []
            for i, s in enumerate(state):
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i)))
                s.action = ag(obs) if i == seat else opp(obs)
                acts.append(s.action)
            log.append((state[0].observation.farms[seat]['money'], acts[seat]))
            K.interpreter(state, env); state[0].observation.step = step
    return log
A, B = run(sys.argv[3]), run(sys.argv[4])
n = 0
for t, (a, b) in enumerate(zip(A, B)):
    if a[0] != b[0] or ('units' in sys.argv and (a[1]['farmer'], a[1]['hands']) != (b[1]['farmer'], b[1]['hands'])):
        print('step', t, 'd%dh%d' % (t // 24, t % 24), 'money', a[0], b[0])
        print('  A', json.dumps(a[1])[:600]); print('  B', json.dumps(b[1])[:600])
        n += 1
        if n >= 6: break
