#!/usr/bin/env python3
"""Feasibility probe: can the tape's own day be re-sequenced to deliver premium goods earlier?

    python tools/dayprobe.py runs/labor2.jsonl OUT.jsonl [agent] [first_day] [last_day] [secs] [procs]

For each logged day of our seat, CP-SAT gets exactly the tape's effective ops (same units, same
start hour and spawn tile, 24 turns, each op 1 turn, Manhattan walking) and re-orders each unit's
day. Safety rules (conservative, so a feasible answer is a real schedule):
  - ops on the same farm tile keep their original order (any units; same-step ops keep unit order)
  - per unit, every consuming op (FEED wheat, FERTILIZE, PLACE item, animal PLACE) stays after the
    source op that supplied it in FIFO order (PICKUP, HARVEST gain, COLLECT_FERTILIZER)
  - per unit, a DROP stays after the consuming ops that preceded it and before the sources that
    followed it; DROPs and non-premium shed PLACEs may only move earlier (other units may PICKUP it)
  - PICKUP, PLANT and animal PLACE may only move later (the goods arrive at their original time)
  - plant HARVESTs may only move earlier (no decay); animal harvests, WATER, CARE, FEED are free
  - ops before the last hand spawns (hour F) are frozen; routes start at F from logged positions
Modes (env PROBE_MODES, default all three):
  check    fix every op at its original turn (the tape must satisfy the model)
  reorder  same ops, minimize premium arrival (sum units x arrival hour, 24 = night drop)
  place    reorder + up to 4 optional 1-turn PLACE stops per unit at shed tiles
Premium = MILK, WOOL, STRAWBERRY (the oracle's eggs value is 0).
"""
import json, sys, time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
PREMIUM = ('MILK', 'WOOL', 'STRAWBERRY')
ANIMALS = ('GOOSE', 'COW', 'SHEEP')
NIGHT = 24


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def day_jobs(turns, seat, day, freeze=True):
    """Units {u: (t0, pos0, [jobs])}; job = dict(u, t, loc, op, args, gain, frozen).

    freeze: hands spawn on the least-occupied shed tile, so the replay follows the agent's own
    commands until the last hand of the day has spawned (hour F); ops before F are frozen at
    their turn and each unit's route starts at F from its logged position."""
    units, where = {}, {}
    for t in sorted((t for t in turns if t[1] == seat and t[0] // 24 == day), key=lambda t: (t[0], t[2])):
        step, _, u, op, cls, x, y, args, gain = t
        h = step % 24
        where[(u, h)] = (x, y)
        if u not in units:
            units[u] = [h, (x, y), []]
        if cls in ('MOVE', 'PASS') or cls.startswith('NOOP'):
            continue
        units[u][2].append(dict(u=u, t=h, loc=(x, y), op=op, args=args, gain=gain or {}, frozen=False))
    F = max((v[0] for v in units.values()), default=0) if freeze else 0
    for u, v in units.items():
        if F > v[0] and (u, F) in where:
            v[0], v[1] = F, where[(u, F)]
        for j in v[2]:
            j['frozen'] = j['t'] < F
    return {u: tuple(v) for u, v in units.items()}, F


def resources(job):
    """(sources {item: n}, sinks {item: n}) of one op for the unit's own inventory."""
    op, a = job['op'], job['args']
    if op == 'PICKUP' and a:
        return {a[0]: int(a[1]) if len(a) > 1 else 1}, {}
    if op == 'HARVEST':
        return dict(job['gain']), {}
    if op == 'COLLECT_FERTILIZER':
        return {'FERTILIZER': 1}, {}
    if op == 'FEED':
        return {}, {'WHEAT': 1}
    if op == 'FERTILIZE':
        return {}, {'FERTILIZER': 1}
    if op == 'PLACE' and a:
        return {}, {a[0]: 1 if a[0] in ANIMALS else (int(a[1]) if len(a) > 1 else 1)}
    return {}, {}


def solve(units, mode, secs, workers=4):
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    jobs = [j for u in sorted(units) for j in units[u][2]]
    for k, j in enumerate(jobs):
        j['k'] = k
        lo, hi = units[j['u']][0], NIGHT - 1
        op = j['op']
        if mode == 'check' or j['frozen']:
            lo = hi = j['t']
        else:
            if op in ('PICKUP', 'PLANT') or (op == 'PLACE' and j['args'] and j['args'][0] in ANIMALS):
                lo = max(lo, j['t'])
            if op == 'DROP' or (op == 'PLACE' and j['args'] and j['args'][0] not in ANIMALS and j['args'][0] not in PREMIUM):
                hi = min(hi, j['t'])
            if op == 'HARVEST' and not any(g in ('EGG', 'MILK', 'WOOL') for g in j['gain']):
                hi = min(hi, j['t'])
        j['s'] = m.NewIntVar(lo, hi, 's%d' % k)
    # same-tile order across units (shed ops do not touch the tile)
    bytile = defaultdict(list)
    for j in jobs:
        if j['op'] not in ('PICKUP', 'DROP') and not (j['op'] == 'PLACE' and j['args'] and j['args'][0] not in ANIMALS):
            bytile[j['loc']].append(j)
    for lst in bytile.values():
        lst.sort(key=lambda j: (j['t'], j['u']))
        for a, b in zip(lst, lst[1:]):
            if a['t'] == b['t']:
                m.Add(b['s'] >= a['s'] + (1 if a['u'] > b['u'] else 0))
            else:
                m.Add(b['s'] >= a['s'] + 1)
    # per-unit inventory precedence
    opt_nodes = {}
    for u, (t0, p0, js) in units.items():
        fifo = defaultdict(list)   # item -> [[job, remaining]]
        for idx, j in enumerate(js):
            src, snk = resources(j)
            for it, n in snk.items():
                need = n
                while need > 0 and fifo[it]:
                    s = fifo[it][0]
                    m.Add(j['s'] >= s[0]['s'] + 1)
                    q = min(need, s[1]); s[1] -= q; need -= q
                    if s[1] == 0:
                        fifo[it].pop(0)
            for it, n in src.items():
                fifo[it].append([j, n])
            if j['op'] == 'DROP':
                fifo.clear()
                for i2, j2 in enumerate(js):
                    s2, k2 = resources(j2)
                    if i2 < idx and k2:
                        m.Add(j['s'] >= j2['s'] + 1)
                    if i2 > idx and s2:
                        m.Add(j2['s'] >= j['s'] + 1)
        # routing: one circuit per unit over depot + jobs (+ optional shed PLACE stops)
        live = [j for j in js if not j['frozen']]
        nodes = [('depot', p0)] + [('job', j) for j in live]
        if mode == 'place':
            for q in SHED:
                v = m.NewIntVar(t0, NIGHT - 1, 'o%d_%d_%d' % (u, q[0], q[1]))
                nodes.append(('opt', {'loc': q, 's': v, 'u': u}))
        arcs = []
        pres = {}
        # hint: the tape's own order, no optional stops
        order = [0] + sorted(range(1, len(live) + 1), key=lambda a: (live[a - 1]['t']))
        hint_next = {order[i]: order[i + 1] for i in range(len(order) - 1)}
        hint_next[order[-1]] = 0
        for a in range(len(nodes)):
            for b in range(len(nodes)):
                if a == b:
                    if nodes[a][0] == 'opt':
                        lit = m.NewBoolVar('')
                        arcs.append((a, a, lit))
                        pres[a] = lit.Not()
                        m.AddHint(lit, 1)
                    continue
                lit = m.NewBoolVar('')
                arcs.append((a, b, lit))
                m.AddHint(lit, 1 if hint_next.get(a) == b else 0)
                if b == 0:
                    continue
                nb = nodes[b][1]
                if a == 0:
                    # a hand spawns on the least-occupied shed tile, which depends on the other units:
                    # plan from the farthest one (the farmer's daily spawn is fixed)
                    d0 = dist(p0, nb['loc'])
                    m.Add(nb['s'] >= t0 + d0).OnlyEnforceIf(lit)
                else:
                    na = nodes[a][1]
                    m.Add(nb['s'] >= na['s'] + 1 + dist(na['loc'], nb['loc'])).OnlyEnforceIf(lit)
        m.AddCircuit(arcs)
        opt_nodes[u] = [(nodes[a][1], pres[a]) for a in pres]
        if mode == 'check':
            pass
    # delivery objective
    terms = []
    D_all = []
    for u, (t0, p0, js) in units.items():
        for j in js:
            w = sum(n for it, n in j['gain'].items() if it in PREMIUM)
            if j['op'] != 'HARVEST' or w == 0:
                continue
            items = {it for it in j['gain'] if it in PREMIUM}
            cands = [(e['s'], None) for e in js if e['op'] == 'DROP' or (e['op'] == 'PLACE' and e['args'] and e['args'][0] in items)]
            cands += [(o['s'], p) for o, p in opt_nodes.get(u, [])]
            D = m.NewIntVar(0, NIGHT, '')
            ch = []
            for s, p in cands:
                c = m.NewBoolVar('')
                m.Add(s >= j['s'] + 1).OnlyEnforceIf(c)
                m.Add(D >= s).OnlyEnforceIf(c)
                if p is not None:
                    m.AddImplication(c, p)
                ch.append(c)
            night = m.NewBoolVar('')
            m.Add(D >= NIGHT).OnlyEnforceIf(night)
            m.AddExactlyOne(ch + [night])
            terms.append((w, D))
            D_all.append((w, D, j))
    nopt = sum(p for lst in opt_nodes.values() for _, p in lst) if mode == 'place' else 0
    # tiny tie-break: fewer optional stops
    m.Minimize(sum(w * D for w, D in terms) * 10 + nopt)
    for j in jobs:
        m.AddHint(j['s'], j['t'])
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = secs
    sv.parameters.num_workers = workers
    st = sv.Solve(m)
    name = sv.StatusName(st)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return dict(status=name)
    arr = [(w, sv.Value(D), j['t'], sv.Value(j['s'])) for w, D, j in D_all]
    schedule = {}
    for u, (t0, p0, js) in units.items():
        rows = [(sv.Value(j['s']), list(j['loc']), j['op'], j['args']) for j in js if not j['frozen']]
        rows += [(sv.Value(o['s']), list(o['loc']), 'SHEDPLACE', []) for o, p in opt_nodes.get(u, []) if sv.Value(p)]
        schedule[u] = (t0, list(p0), sorted(rows, key=lambda x: x[0]))
    return dict(status=name, units=sum(w for w, *_ in arr),
                sum_arr=sum(w * a for w, a, *_ in arr),
                before22=sum(w for w, a, *_ in arr if a < 22),
                opt_stops=int(sum(sv.Value(p) for lst in opt_nodes.values() for _, p in lst)) if mode == 'place' else 0,
                bound=sv.BestObjectiveBound() / 10.0, schedule=schedule)


def original_arrivals(units):
    tot = before = n = 0
    for u, (t0, p0, js) in units.items():
        for j in js:
            w = sum(k for it, k in j['gain'].items() if it in PREMIUM)
            if j['op'] != 'HARVEST' or w == 0:
                continue
            items = {it for it in j['gain'] if it in PREMIUM}
            a = next((e['t'] for e in js if e['t'] > j['t'] and (e['op'] == 'DROP' or (e['op'] == 'PLACE' and e['args'] and e['args'][0] in items))), NIGHT)
            tot += w * a; n += w; before += w if a < 22 else 0
    return n, tot, before


def job(args):
    path, idx, want, day, secs = args
    with open(path, encoding='utf-8') as f:
        r = json.loads(f.readlines()[idx])
    seat = r['names'].index(want)
    out = dict(seed=r['seed'], seat=seat, day=day)
    units, F = day_jobs(r['turns'], seat, day)
    n, tot, before = original_arrivals(units)
    out.update(prem_units=n, orig_sum=tot, orig_before22=before, n_units=len(units), freeze_hour=F,
               n_ops=sum(len(v[2]) for v in units.values()))
    import os
    for mode in os.environ.get('PROBE_MODES', 'check,reorder,place').split(','):
        t = time.time()
        res = solve(day_jobs(r['turns'], seat, day)[0], mode, secs if mode != 'check' else 30)
        out[mode] = dict(res, secs=round(time.time() - t, 1))
    return out


if __name__ == '__main__':
    path, out = sys.argv[1], sys.argv[2]
    want = sys.argv[3] if len(sys.argv) > 3 else 'nr4'
    d0, d1 = int(sys.argv[4]) if len(sys.argv) > 4 else 11, int(sys.argv[5]) if len(sys.argv) > 5 else 28
    secs = float(sys.argv[6]) if len(sys.argv) > 6 else 30
    procs = int(sys.argv[7]) if len(sys.argv) > 7 else 3
    n = sum(1 for _ in open(path, encoding='utf-8'))
    jobs_ = [(path, i, want, d, secs) for i in range(n) for d in range(d0, d1 + 1)]
    with ProcessPoolExecutor(procs) as ex, open(out, 'w', encoding='utf-8') as fo:
        for r in ex.map(job, jobs_):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            c, ro, pl = r.get('check', {}), r.get('reorder', {}), r.get('place', {})
            print('seed %d day %2d units %2d ops %3d prem %3d | orig sum %4d <22 %3d | check %s | reorder %s sum %s <22 %s | place %s sum %s <22 %s stops %s' % (
                r['seed'], r['day'], r['n_units'], r['n_ops'], r['prem_units'], r['orig_sum'], r['orig_before22'], c.get('status'),
                ro.get('status'), ro.get('sum_arr'), ro.get('before22'), pl.get('status'), pl.get('sum_arr'), pl.get('before22'), pl.get('opt_stops')), flush=True)
