#!/usr/bin/env python3
"""Record sub 52's daily routing instances (farm.plan_routes -> routing.solve) from real games.

    python submissions/submission_52/tools/routedump.py OUT.jsonl SEED0 N [rival=cha22] [workers=4]

One game per seed (sub 52 in seat 0). Every solve() call made at hours 0-3 (the calls that set
the day's hires) is written with its stops, fleet, `fixed` and the solver's answer.
"""
import contextlib, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def game(arg):
    seed, rival = arg
    os.chdir(ROOT)
    for p in ('submissions/submission_52/src', 'submissions/submission_52/tools', 'submissions/submission_53/tools'):
        if p not in sys.path:
            sys.path.insert(0, p)
    import farm, routing
    import gauntlet as G
    from kaggle_environments import make
    rows = []
    solve0 = farm.solve
    cur = {'obs': None}

    def solve(stops, vehicles, budget=0.4, fixed=None, evals=30000, hint=None):
        n, routes, dropped, ov = solve0(stops, vehicles, budget=budget, fixed=fixed, evals=evals, hint=hint)
        o = cur['obs']
        if o is not None and o['hour'] <= 3:
            rows.append(dict(
                seed=seed, day=o['day'], hour=o['hour'], fixed=fixed, hires_today=o['farms'][o['player']].get('hires_today', 0),
                stops=[dict(pos=list(s.pos), service=s.service, need=s.need, gain=s.gain, value=s.value, due=s.due, key=list(s.key)) for s in stops],
                fleet=[dict(pos=list(v.pos), t0=v.t0, inv=v.inv, end=v.end) for v in vehicles],
                n=n, routes=[[list(k) for k in rt] for rt in routes], dropped=[list(k) for k in dropped], overflow=ov,
                route_times=[routing.route_time(vehicles[r], stops, [next(i for i, s in enumerate(stops) if list(s.key) == list(k)) for k in rt]) for r, rt in enumerate(routes)]))
        return n, routes, dropped, ov

    farm.solve = solve
    agent0 = farm.agent

    def agent(obs, cfg=None):
        cur['obs'] = obs
        return agent0(obs, cfg)

    G._CACHE.clear()
    riv = G._agent(rival)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
        env.run([agent, riv])
    m = [env.steps[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
    return rows, dict(seed=seed, money=m)


if __name__ == '__main__':
    out, s0, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rival = sys.argv[4] if len(sys.argv) > 4 else 'cha22'
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    with ProcessPoolExecutor(workers) as ex, open(out, 'w', encoding='utf-8') as fo:
        for rows, res in ex.map(game, [(s0 + i, rival) for i in range(n)]):
            for r in rows:
                fo.write(json.dumps(r) + '\n')
            print(res, len(rows), 'instances', flush=True)
