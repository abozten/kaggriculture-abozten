#!/usr/bin/env python3
"""Re-solve recorded routing instances with routing.py at larger evaluation budgets.

    python submissions/submission_52/tools/routebudget.py DUMP.jsonl ORT.jsonl EVALS1,EVALS2,... [procs=6]

Compares units, hire cost and lateness (orvrp.heuristic metrics) with the recorded answer and OR-Tools.
"""
import json, sys, time, os
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src')); sys.path.insert(0, HERE)


def job(arg):
    inst, evals = arg
    import routing, orvrp
    stops = [routing.Stop(tuple(s['pos']), s['service'], s['need'], s['value'], key=tuple(s['key']), gain=s['gain'], due=s['due']) for s in inst['stops']]
    fleet = [routing.Vehicle(tuple(v['pos']), v['t0'], v['inv'], end=v['end']) for v in inst['fleet']]
    t = time.time()
    n, routes, dropped, ov = routing.solve(stops, fleet, budget=600, fixed=inst['fixed'], evals=evals, hint=inst['n'])
    secs = time.time() - t
    i2 = dict(inst, n=n, routes=[[list(k) for k in rt] for rt in routes])
    return dict(seed=inst['seed'], day=inst['day'], evals=evals, secs=round(secs, 2), ov=ov, drop=len(dropped), **orvrp.heuristic(i2))


if __name__ == '__main__':
    dump, ort, evs = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
    procs = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    O = {(r['seed'], r['day']): r for r in (json.loads(l) for l in open(ort))}
    insts = [i for i in (json.loads(l) for l in open(dump)) if i['hour'] == 0 and (i['seed'], i['day']) in O]
    import statistics as S
    with ProcessPoolExecutor(procs) as ex:
        for ev in evs:
            res = list(ex.map(job, [(i, ev) for i in insts]))
            d_cost = [r['hire_cost'] - O[(r['seed'], r['day'])]['heur']['hire_cost'] for r in res]
            d_ort = [r['hire_cost'] - O[(r['seed'], r['day'])]['ort']['hire_cost'] for r in res if r['day'] < 29 and 'hire_cost' in O[(r['seed'], r['day'])]['ort']]
            print('evals %6d  secs mean %.2f max %.2f | hire vs recorded %+.1f/inst | vs OR-Tools (days<29) %+.1f/inst | late mean %.1f (rec %.1f, OR %.1f) | ov>0 %d' % (
                ev, S.mean(r['secs'] for r in res), max(r['secs'] for r in res), S.mean(d_cost), S.mean(d_ort),
                S.mean(r['late'] for r in res), S.mean(O[(r['seed'], r['day'])]['heur']['late'] for r in res),
                S.mean(O[(r['seed'], r['day'])]['ort']['late'] for r in res if O[(r['seed'], r['day'])]['ort'].get('late') is not None),
                sum(1 for r in res if r['ov'] > 0)), flush=True)
