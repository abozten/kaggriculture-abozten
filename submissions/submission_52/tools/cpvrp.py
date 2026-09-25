#!/usr/bin/env python3
"""Exact benchmark for sub 52's daily router: CP-SAT on the recorded routing instances.

    python submissions/submission_52/tools/cpvrp.py DUMP.jsonl OUT.jsonl [secs=60] [min_day=10] [hours=0] [procs=3] [K=16]

Same semantics as src/routing.py:
  - vehicles = recorded fleet (existing units act from `hour`, hires from hour+1 on shed tiles);
    the first `fixed` vehicles are always used; a hire costs fib(hires_today + k)
  - a stop takes `service` turns; travel is Manhattan; every route ends by turn 24 (hard)
  - a route that needs inputs (wheat / fertilizer / animals) starts at the shed tile nearest the
    vehicle, one PICKUP turn per input type (gains collected en route are ignored: pessimistic)
  - soft deadlines (`due`): LATE=2 per turn late, like routing.py
Objective: hire cost x 1000 + lateness x 2 + total route time (routing.py's order of priorities).
Arcs are limited to each stop's K nearest stops (plus depot / pickup / end). routing.py's solution
is the hint, so the answer is never worse than the heuristic (when the hint is feasible here).
"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
END = 24
LATE = 2


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def near_shed(p):
    return min(SHED, key=lambda s: (dist(p, s), s))


def fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def heuristic_metrics(inst):
    """Units, hire cost, lateness, total time of routing.py's own answer (its route_eval rules)."""
    stops = {tuple(s['key']): s for s in inst['stops']}
    fleet = inst['fleet']
    hour = inst['hour']
    existing = sum(1 for v in fleet if v['t0'] == hour)
    late_tot = time_tot = 0
    for r, rt in enumerate(inst['routes']):
        v = fleet[r]
        t, pos = v['t0'], tuple(v['pos'])
        need = {}
        for k in rt:
            for it, n in stops[tuple(k)]['need'].items():
                need[it] = 1
        if need:
            s = near_shed(pos); t += dist(pos, s) + len(need); pos = s
        for k in rt:
            st = stops[tuple(k)]
            t += dist(pos, tuple(st['pos'])) + st['service']; pos = tuple(st['pos'])
            if st['due'] is not None and t > st['due']:
                late_tot += t - st['due']
        time_tot += t - v['t0'] if rt else 0
    n = inst['n']
    hires = max(0, n - existing)
    cost = sum(fib(inst['hires_today'] + k) for k in range(hires))
    return dict(n=n, hire_cost=cost, late=late_tot, time=time_tot)


def solve(inst, secs, K=16, workers=4):
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    S = inst['stops']
    fleet = inst['fleet']
    hour = inst['hour']
    existing = sum(1 for v in fleet if v['t0'] == hour)
    fixed = inst['fixed'] or 1
    nS = len(S)
    pos = [tuple(s['pos']) for s in S]
    serv = [int(s['service']) for s in S]
    types = sorted({it for s in S for it in s['need']})
    start = [m.NewIntVar(0, END, 'st%d' % i) for i in range(nS)]
    for i in range(nS):
        m.Add(start[i] + serv[i] <= END)
    # K-nearest arcs
    near = []
    for i in range(nS):
        order = sorted((j for j in range(nS) if j != i), key=lambda j: dist(pos[i], pos[j]))
        near.append(set(order[:K]))
    nbr = [set() for _ in range(nS)]
    for i in range(nS):
        for j in near[i]:
            nbr[i].add(j); nbr[j].add(i)
    key_idx0 = {tuple(s['key']): i for i, s in enumerate(S)}
    for rt in inst['routes']:
        ids = [key_idx0[tuple(k)] for k in rt]
        for a, b in zip(ids, ids[1:]):
            nbr[a].add(b); nbr[b].add(a)
    # hint times: routing.py's schedule (pickup first, then stops in order, no waiting)
    hint_start, hint_first = {}, {}
    for r, rt in enumerate(inst['routes']):
        V = fleet[r]
        ids = [key_idx0[tuple(k)] for k in rt]
        t, p = int(V['t0']), tuple(V['pos'])
        if any(S[i]['need'] for i in ids):
            q = near_shed(p); t += dist(p, q) + len({it for i in ids for it in S[i]['need']}); p = q
        for i in ids:
            t += dist(p, pos[i]); hint_start[i] = t; t += serv[i]; p = pos[i]
    visit = [[None] * len(fleet) for _ in range(nS)]
    used = []
    late_terms, time_terms, hire_terms = [], [], []
    hint_route = {}
    key_idx = {tuple(s['key']): i for i, s in enumerate(S)}
    for r, rt in enumerate(inst['routes']):
        for q, k in enumerate(rt):
            hint_route[key_idx[tuple(k)]] = (r, q)
    for v, V in enumerate(fleet):
        u = m.NewBoolVar('u%d' % v)
        used.append(u)
        if v < fixed:
            m.Add(u == 1)
        if v >= existing:
            k = v - existing
            hire_terms.append(fib(inst['hires_today'] + k) * u)
            if v + 1 < len(fleet):
                pass
        p0, t0 = tuple(V['pos']), int(V['t0'])
        ps = near_shed(p0)
        # nodes: 0 depot, 1 pickup, 2.. stops
        arcs = []
        lit = {}
        pick_in = m.NewBoolVar('')          # pickup node visited
        uses = {}
        for it in types:
            uses[it] = m.NewBoolVar('')
            m.AddImplication(uses[it], pick_in)
        pick_serv = sum(uses.values()) if uses else 0
        # depot self-loop = vehicle unused
        dself = m.NewBoolVar('')
        arcs.append((0, 0, dself))
        m.Add(dself == u.Not())
        arcs.append((1, 1, pick_in.Not()))
        # depot -> pickup, pickup -> stop, depot -> stop, stop -> stop, stop -> depot
        dp = m.NewBoolVar(''); arcs.append((0, 1, dp)); m.Add(dp == pick_in)
        pend = m.NewBoolVar(''); arcs.append((1, 0, pend))   # pickup then nothing (never useful)
        m.Add(pend == 0)
        for i in range(nS):
            x = m.NewBoolVar('')          # vehicle v visits stop i
            visit[i][v] = x
            arcs.append((i + 2, i + 2, x.Not()))
            m.AddImplication(x, u)
            for it in S[i]['need']:
                m.AddImplication(x, uses[it])
            a = m.NewBoolVar(''); arcs.append((0, i + 2, a))
            m.Add(start[i] >= t0 + dist(p0, pos[i])).OnlyEnforceIf(a)
            m.AddImplication(a, pick_in.Not())
            b = m.NewBoolVar(''); arcs.append((1, i + 2, b))
            m.Add(start[i] >= t0 + dist(p0, ps) + pick_serv + dist(ps, pos[i])).OnlyEnforceIf(b)
            c = m.NewBoolVar(''); arcs.append((i + 2, 0, c))
            lit[(0, i)] = a; lit[(1, i)] = b; lit[(i, 'end')] = c
            for j in nbr[i]:
                y = m.NewBoolVar(''); arcs.append((i + 2, j + 2, y))
                m.Add(start[j] >= start[i] + serv[i] + dist(pos[i], pos[j])).OnlyEnforceIf(y)
                lit[(i, j)] = y
        m.AddCircuit(arcs)
        # hint: routing.py's route for this vehicle (arcs, pickup, visits)
        rt = [key_idx[tuple(k)] for k in inst['routes'][v]] if v < len(inst['routes']) else []
        on = set()
        if rt:
            needs = {it for i in rt for it in S[i]['need']}
            if needs:
                on.add((0, 1)); on.add((1, rt[0]))
            else:
                on.add((0, rt[0]))
            for a_, b_ in zip(rt, rt[1:]):
                on.add((a_, b_))
            on.add((rt[-1], 'end'))
            for it in types:
                m.AddHint(uses[it], 1 if it in needs else 0)
            m.AddHint(pick_in, 1 if needs else 0)
        else:
            for it in types:
                m.AddHint(uses[it], 0)
            m.AddHint(pick_in, 0)
        m.AddHint(dp, 1 if (0, 1) in on else 0)
        m.AddHint(dself, 0 if rt else 1)
        for kk, L_ in lit.items():
            kk2 = (0, kk[1]) if kk[0] == 0 else (1, kk[1]) if kk[0] == 1 and kk[1] != 'end' else kk
            if kk[0] == 0:
                m.AddHint(L_, 1 if (0, kk[1]) in on else 0)
            elif kk[0] == 1:
                m.AddHint(L_, 1 if (1, kk[1]) in on else 0)
            else:
                m.AddHint(L_, 1 if kk in on else 0)
        m.AddHint(u, 1 if rt else 0)
        for i in range(nS):
            m.AddHint(visit[i][v], 1 if i in rt else 0)
        # route time of this vehicle: last completion - t0 (approx by sum of per-stop completion slack)
        # (lexicographic tie-break only)
    for i, t_ in hint_start.items():
        m.AddHint(start[i], t_)
    for i in range(nS):
        m.AddExactlyOne([visit[i][v] for v in range(len(fleet))])
        if S[i]['due'] is not None:
            L = m.NewIntVar(0, END, '')
            m.Add(L >= start[i] + serv[i] - int(S[i]['due']))
            late_terms.append(L)
        time_terms.append(start[i])
    for v in range(existing, len(fleet) - 1):
        m.Add(used[v] >= used[v + 1])      # hires in order
    m.Minimize(1000 * sum(hire_terms) + LATE * 10 * sum(late_terms) + sum(time_terms))
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = secs
    sv.parameters.num_workers = workers
    st = sv.Solve(m)
    name = sv.StatusName(st)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return dict(status=name)
    n = sum(sv.Value(u) for u in used)
    hires = max(0, n - existing)
    late = sum(sv.Value(L) for L in late_terms)
    return dict(status=name, n=n, hire_cost=sum(fib(inst['hires_today'] + k) for k in range(hires)), late=late,
                obj=sv.ObjectiveValue(), bound=sv.BestObjectiveBound())


def job(arg):
    inst, secs, K = arg
    t = time.time()
    h = heuristic_metrics(inst)
    c = solve(inst, secs, K)
    return dict(seed=inst['seed'], day=inst['day'], hour=inst['hour'], stops=len(inst['stops']),
                work=sum(s['service'] for s in inst['stops']), fixed=inst['fixed'], heur=h, cp=c, secs=round(time.time() - t, 1))


if __name__ == '__main__':
    dump, out = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 60
    min_day = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    hours = {int(h) for h in (sys.argv[5] if len(sys.argv) > 5 else '0').split(',')}
    procs = int(sys.argv[6]) if len(sys.argv) > 6 else 3
    K = int(sys.argv[7]) if len(sys.argv) > 7 else 16
    insts = [json.loads(l) for l in open(dump)]
    insts = [i for i in insts if i['day'] >= min_day and i['hour'] in hours]
    with ProcessPoolExecutor(procs) as ex, open(out, 'w', encoding='utf-8') as fo:
        for r in ex.map(job, [(i, secs, K) for i in insts]):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            h, c = r['heur'], r['cp']
            print('seed %d day %2d h%d stops %3d work %3d | heur n %2d hire $%4d late %3d | cp %s n %s hire $%s late %s  (%.0fs)' % (
                r['seed'], r['day'], r['hour'], r['stops'], r['work'], h['n'], h['hire_cost'], h['late'],
                c['status'], c.get('n'), c.get('hire_cost'), c.get('late'), r['secs']), flush=True)
