"""Execution health of a candidate over seeds (CRN): no-op unit actions per day-block, short fills,
money at day 10/20/30, and the route switches. python health.py CAND OPP SEED [SEED...]"""
import sys, pickle, contextlib, io, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'submissions/submission_53/tools'); sys.path.insert(0, 'submissions/submission_58/tools')
sys.path.insert(0, 'submissions/submission_59/tools')
import rg; rg.crn_patch()
import fastsim, gauntlet_fast, diverge as D
from kaggle_environments.envs.kaggriculture import kaggriculture as K
cand, oppn = sys.argv[1], sys.argv[2]
for sd in map(int, sys.argv[3:]):
    g = {}
    exec(compile(open(gauntlet_fast.gauntlet.AGENTS[cand]).read(), 'm', 'exec'), g)
    impl = g.get('_IMPL_C'); ag = g['agent']
    opp = gauntlet_fast._agent(oppn)
    with contextlib.redirect_stdout(io.StringIO()):
        state, env = fastsim.new_state(sd, 720)
    nc = collections.Counter(); ops = collections.Counter(); money = []; sw = []
    last = None
    for step in range(1, 720):
        for i, s in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i)))
            if i == 0:
                s.action = ag(obs)
                for f in D.failures(obs, s.action, 0):
                    nc[(step - 1) // 240]; nc[(step - 1) // 240] += 1
                    ops[f[2][0] if f[2] else f[0]] += 1
            else:
                with contextlib.redirect_stdout(io.StringIO()):
                    s.action = opp(obs)
        if impl is not None:
            r = impl.players.get(0, {}).get('route')
            if r != last:
                sw.append((step - 1, r)); last = r
        K.interpreter(state, env); state[0].observation.step = step
        if step in (240, 480, 719):
            money.append(state[0].observation.farms[0]['money'])
    print(sd, 'money d10/20/end', [round(m) for m in money], 'opp', round(state[0].observation.farms[1]['money']),
          'noops by 10-day', [nc[k] for k in range(3)], dict(ops.most_common(5)), 'switches', len(sw), flush=True)
