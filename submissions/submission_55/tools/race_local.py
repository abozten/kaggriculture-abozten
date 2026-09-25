#!/usr/bin/env python3
"""Per-unit market log of local games (same format as race.py), for same-world comparisons.

    python tools/race_local.py OUT.jsonl JOBS.json [workers]      # JOBS: [[agentA, agentB, seed], ...]

Agents come from submission_53/tools/gauntlet.py's registry. The game runs through the official
env.run; every committed market unit is logged as [step, seat, op, item, price, inv_before].
"""
import contextlib, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, '..', '..', 'submission_53', 'tools')


def play(job):
    a, b, seed = job
    sys.path.insert(0, G)
    import gauntlet
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    units = []; cur = {'step': 0, 'farms': None}
    commit0, market0 = K._commit_unit, K._process_market

    def commit(op, item, price, farm, private, mk, shed_capacity=100):
        inv = mk['inventory'].get(item)
        ok = commit0(op, item, price, farm, private, mk, shed_capacity)
        if ok:
            pid = next((k for k, f in enumerate(cur['farms']) if f is farm), -1)
            units.append([cur['step'], pid, op, item, price, inv])
        return ok

    def market(state, env):
        cur['step'] = int(state[0].observation.get('step', 0) or 0)
        cur['farms'] = state[0].observation.farms
        return market0(state, env)

    K._commit_unit, K._process_market = commit, market
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            gauntlet._CACHE.clear() if hasattr(gauntlet, '_CACHE') else None
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            env.run([gauntlet._agent(a), gauntlet._agent(b)])
        st = env.steps
        money = [st[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
        return dict(ep='local', seed=seed, names=[a, b], money=money, units=units,
                    shops=list(st[-1][0]['observation']['town']['unlocked_shops']),
                    inv=[dict(st[t][0]['observation']['market']['inventory']) for t in range(len(st))],
                    status=[st[-1][i]['status'] for i in (0, 1)])
    finally:
        K._commit_unit, K._process_market = commit0, market0


if __name__ == '__main__':
    jobs = [tuple(j) for j in json.load(open(sys.argv[2]))]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    with ProcessPoolExecutor(workers) as ex, open(sys.argv[1], 'w', encoding='utf-8') as fo:
        for r in ex.map(play, jobs):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            print(r['names'], r['seed'], r['money'], r['status'], flush=True)
