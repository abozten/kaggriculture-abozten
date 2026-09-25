#!/usr/bin/env python3
"""Benchmark sub 52's daily router against OR-Tools' routing solver (guided local search).

    python submissions/submission_52/tools/orvrp.py DUMP.jsonl OUT.jsonl [secs=20] [min_day=10] [hours=0] [procs=4]

Model (routing.py semantics, pickups made flexible):
  - vehicles = recorded fleet: start tile and first turn; routes end by turn 24 (hard)
  - existing units cost 0; the k-th hire costs fib(hires_today + k) (fixed cost x 1000)
  - a stop takes `service` turns; travel is Manhattan
  - inputs: per vehicle and input type an optional shed PICKUP node (1 turn) at the shed tile
    nearest the vehicle's start; a stop that needs the input must come after it on the route
    (counter dimension; what the unit carries and gains en route counts). routing.py forces the pickup
    before the first stop; here it may be mid-route
  - soft deadlines: 20 per turn of completion past `due` (routing.py: LATE = 2 on its time scale)
Objective: 1000 x hire cost + total travel + lateness. The solve starts from routing.py's routes.
"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
END = 24
BIGCAP = 1000


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def near_shed(p):
    return min(SHED, key=lambda s: (dist(p, s), s))


def fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def solve(inst, secs):
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    S = inst['stops']
    fleet = inst['fleet']
    hour = inst['hour']
    existing = sum(1 for v in fleet if v['t0'] == hour)
    nV = len(fleet)
    types = sorted({it for s in S for it in s['need']})
    # nodes: stops 0..nS-1, pickups (v, type), starts, one shared end
    loc, serv, kind = [], [], []
    for s in S:
        loc.append(tuple(s['pos'])); serv.append(int(s['service'])); kind.append(('stop', None))
    pick = {}
    for v, V in enumerate(fleet):
        for it in types:
            pick[(v, it)] = len(loc)
            loc.append(near_shed(tuple(V['pos']))); serv.append(1); kind.append(('pick', (v, it)))
    starts = []
    for v, V in enumerate(fleet):
        starts.append(len(loc)); loc.append(tuple(V['pos'])); serv.append(0); kind.append(('start', v))
    end = len(loc); loc.append(None); serv.append(0); kind.append(('end', None))
    N = len(loc)
    man = pywrapcp.RoutingIndexManager(N, nV, starts, [end] * nV)
    R = pywrapcp.RoutingModel(man)

    def d(a, b):
        if loc[a] is None or loc[b] is None:
            return 0
        return dist(loc[a], loc[b])

    def travel_cb(i, j):
        return d(man.IndexToNode(i), man.IndexToNode(j))

    def time_cb(i, j):
        a, b = man.IndexToNode(i), man.IndexToNode(j)
        return serv[a] + d(a, b)
    tcb = R.RegisterTransitCallback(travel_cb)
    R.SetArcCostEvaluatorOfAllVehicles(tcb)
    tt = R.RegisterTransitCallback(time_cb)
    R.AddDimension(tt, END, END, False, 'Time')
    T = R.GetDimensionOrDie('Time')
    for v, V in enumerate(fleet):
        T.CumulVar(R.Start(v)).SetRange(int(V['t0']), int(V['t0']))
        T.CumulVar(R.End(v)).SetMax(END)
        if v >= existing:
            R.SetFixedCostOfVehicle(1000 * fib(inst['hires_today'] + v - existing), v)
    for i, s in enumerate(S):
        idx = man.NodeToIndex(i)
        if s['due'] is not None:
            T.SetCumulVarSoftUpperBound(idx, max(0, int(s['due']) - serv[i]), 20)
    # pickups: optional, only on their own vehicle
    for (v, it), node in pick.items():
        idx = man.NodeToIndex(node)
        R.VehicleVar(idx).SetValues([-1, v])
        R.AddDisjunction([idx], 0)
    # input counters: +BIGCAP at the pickup, -need at stops; start = what the unit carries
    for it in types:
        def cb(i, j, it=it):
            a = man.IndexToNode(i)
            k = kind[a]
            if k[0] == 'pick' and k[1][1] == it:
                return BIGCAP
            if k[0] == 'stop':
                return int((S[a]['gain'] or {}).get(it, 0)) - int(S[a]['need'].get(it, 0))
            return 0
        c = R.RegisterTransitCallback(cb)
        R.AddDimensionWithVehicleCapacity(c, 0, [10 * BIGCAP] * nV, False, 'in_' + it)
        D = R.GetDimensionOrDie('in_' + it)
        for v, V in enumerate(fleet):
            D.CumulVar(R.Start(v)).SetValue(int((V['inv'] or {}).get(it, 0)))
    # initial solution: routing.py's routes (with the pickups it implies up front)
    key_idx = {tuple(s['key']): i for i, s in enumerate(S)}
    init = []
    for v in range(nV):
        rt = [key_idx[tuple(k)] for k in inst['routes'][v]] if v < len(inst['routes']) else []
        # routing.py's shortfall: the largest running deficit per input (needs first, then gains)
        bal = dict(fleet[v]['inv'] or {}); short = set()
        for i in rt:
            for it_, n_ in S[i]['need'].items():
                bal[it_] = bal.get(it_, 0) - n_
                if bal[it_] < 0:
                    short.add(it_)
            for it_, n_ in (S[i]['gain'] or {}).items():
                bal[it_] = bal.get(it_, 0) + n_
        needs = [it for it in types if it in short]
        init.append([pick[(v, it)] for it in needs] + rt)
    p = pywrapcp.DefaultRoutingSearchParameters()
    p.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    p.time_limit.FromMilliseconds(int(secs * 1000))
    R.CloseModelWithParameters(p)
    a0 = R.ReadAssignmentFromRoutes(init, True)
    sol = R.SolveFromAssignmentWithParameters(a0, p) if a0 else R.SolveWithParameters(p)
    if sol is None:
        return dict(status='none', init_ok=a0 is not None)
    n = sum(1 for v in range(nV) if not R.IsEnd(sol.Value(R.NextVar(R.Start(v)))))
    used = [v for v in range(nV) if not R.IsEnd(sol.Value(R.NextVar(R.Start(v))))]
    hires = [v for v in used if v >= existing]
    late = 0
    moves = 0
    for v in used:
        i = R.Start(v)
        while not R.IsEnd(i):
            j = sol.Value(R.NextVar(i))
            moves += travel_cb(i, j)
            node = man.IndexToNode(j)
            if node < len(S) and S[node]['due'] is not None:
                late += max(0, sol.Value(T.CumulVar(j)) + serv[node] - int(S[node]['due']))
            i = j
    # the cheapest hires are the first ones: count cost by number of hires
    cost = sum(fib(inst['hires_today'] + k) for k in range(len(hires)))
    return dict(status='ok', init_ok=a0 is not None, n=n, hire_cost=cost, late=late, moves=moves)


def heuristic(inst):
    """routing.py's answer: units, hire cost, lateness and moves (pickup first, as it plans)."""
    S = {tuple(s['key']): s for s in inst['stops']}
    fleet = inst['fleet']
    existing = sum(1 for v in fleet if v['t0'] == inst['hour'])
    late = moves = 0
    for r, rt in enumerate(inst['routes']):
        V = fleet[r]
        t, p = int(V['t0']), tuple(V['pos'])
        bal = dict(V['inv'] or {}); needs = set()
        for k in rt:
            for it, n_ in S[tuple(k)]['need'].items():
                bal[it] = bal.get(it, 0) - n_
                if bal[it] < 0:
                    needs.add(it)
            for it, n_ in (S[tuple(k)]['gain'] or {}).items():
                bal[it] = bal.get(it, 0) + n_
        if needs:
            q = near_shed(p); t += dist(p, q) + len(needs); moves += dist(p, q); p = q
        for k in rt:
            st = S[tuple(k)]
            moves += dist(p, tuple(st['pos'])); t += dist(p, tuple(st['pos'])) + st['service']; p = tuple(st['pos'])
            if st['due'] is not None and t > st['due']:
                late += t - st['due']
    hires = max(0, inst['n'] - existing)
    return dict(n=inst['n'], hire_cost=sum(fib(inst['hires_today'] + k) for k in range(hires)), late=late, moves=moves)


def job(arg):
    inst, secs = arg
    t = time.time()
    return dict(seed=inst['seed'], day=inst['day'], hour=inst['hour'], stops=len(inst['stops']),
                work=sum(s['service'] for s in inst['stops']), fixed=inst['fixed'],
                heur=heuristic(inst), ort=solve(inst, secs), secs=round(time.time() - t, 1))


if __name__ == '__main__':
    dump, out = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 20
    min_day = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    hours = {int(h) for h in (sys.argv[5] if len(sys.argv) > 5 else '0').split(',')}
    procs = int(sys.argv[6]) if len(sys.argv) > 6 else 4
    insts = [json.loads(l) for l in open(dump)]
    insts = [i for i in insts if i['day'] >= min_day and i['hour'] in hours]
    with ProcessPoolExecutor(procs) as ex, open(out, 'w', encoding='utf-8') as fo:
        for r in ex.map(job, [(i, secs) for i in insts]):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            h, o = r['heur'], r['ort']
            print('seed %d day %2d h%d stops %3d work %3d | heur n %2d hire $%4d late %3d moves %3d | ort n %s hire $%s late %s moves %s init %s' % (
                r['seed'], r['day'], r['hour'], r['stops'], r['work'], h['n'], h['hire_cost'], h['late'], h['moves'],
                o.get('n'), o.get('hire_cost'), o.get('late'), o.get('moves'), o.get('init_ok')), flush=True)
