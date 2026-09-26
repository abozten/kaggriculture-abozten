#!/usr/bin/env python3
"""Day-18 gate features: play sub 62 (base) vs an opponent to step 432 (CRN) and record the px
gate's rival telemetry (_PX_REPORT: dumper_step, fr_n, fr_dmg) plus shed stock and prices.

    python submissions/submission_63/tools/eg_probe.py OUT.jsonl OPPS SEED0 NSEEDS [workers]
    python submissions/submission_63/tools/eg_probe.py OUT.jsonl ladder [workers]   # real ladder worlds, no CRN
"""
import contextlib, io, json, os, pickle, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
sys.path.insert(0, ROOT)
STOP = 432


def init(crn=True):
    import rg
    if crn:
        rg.crn_patch()


def probe(job):
    opp, seed = job
    import fastsim, gauntlet, gauntlet_fast
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    ns = {}
    p = os.path.join(ROOT, 'submissions', 'submission_63', 'build', 'base', 'main.py')
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), ns)
        me = [v for v in ns.values() if callable(v)][-1]
        agents = [me, gauntlet_fast._agent(opp)]
        state, env = fastsim.new_state(seed, 720)
        for step in range(1, STOP + 1):
            for i, s in enumerate(state):
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
                s.action = agents[i](obs)
            K.interpreter(state, env)
            state[0].observation.step = step
    o = fastsim.agent_view(state, 0)
    rep = {k: v for k, v in ns['_PX_REPORT'].items() if isinstance(v, (int, float, str))}
    return dict(opp=opp, seed=seed, px=rep, shed=dict(o['private']['shed']), prices=dict(o['market']['prices']),
                inv=dict(o['market']['inventory']), money=[f['money'] for f in o['farms']],
                shops=list(o['town']['unlocked_shops']))


if __name__ == '__main__':
    out = sys.argv[1]
    if sys.argv[2] == 'ladder':
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import eg_bench
        jobs = [(o, s) for _, o, s in eg_bench.ladder_jobs(['base'])]
        workers, crn = (int(sys.argv[3]) if len(sys.argv) > 3 else 8), False
    else:
        opps, s0, n = sys.argv[2].split(','), int(sys.argv[3]), int(sys.argv[4])
        workers, crn = (int(sys.argv[5]) if len(sys.argv) > 5 else 8), True
        jobs = [(o, s) for o in opps for s in range(s0, s0 + n)]
    with ProcessPoolExecutor(workers, initializer=init, initargs=(crn,)) as ex, open(out, 'w') as fo:
        for r in ex.map(probe, jobs):
            fo.write(json.dumps(r) + '\n')
    print('probed', len(jobs))
