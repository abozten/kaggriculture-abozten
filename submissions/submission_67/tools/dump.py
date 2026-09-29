"""Replay DSM tapes (scratch/dsm_bc/tapes) on the bare interpreter and dump BC tensors per DSM seat.

    python submissions/submission_67/tools/dump.py [workers]      (resumable; skips existing npz)

Out: submissions/submission_67/data/<ep>_<seat>.npz with
  grid [T,NCH,10,10] int8, glob [T,NG] f16, mlab [T,NM] int8,
  ut [K] int32 (turn row), units [K,NU] int16, ulab [K] int8;  meta json in the same dir (index.jsonl).
A game is kept only if the replay reproduces the recorded final money exactly.
S67_RELABEL=1: a unit label whose action the engine turns into a no-op (e.g. a second unit collecting the fertilizer an
earlier unit already took this turn) becomes PASS. Checked by running the engine's own _apply_unit_action on a copy of
the farm in engine order, so the replayed game is unchanged; meta 'relabeled' counts them.
"""
import glob, gzip, json, os, pickle, sys, time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(S67))
sys.path.insert(0, os.path.join(S67, 'src'))
sys.path.insert(0, ROOT)
import feat as F  # noqa: E402

OUT = os.path.join(S67, os.environ.get('S67_DATA', 'data'))
RELABEL = bool(int(os.environ.get('S67_RELABEL', '0')))
MOVES = ('NORTH', 'SOUTH', 'EAST', 'WEST', 'PASS')
TAPES = os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes')
KNOWN = [56401245, 56495569, 56498734, 56518845, 56527482, 56541087, 56553722, 56557996,
         56564674, 56571979, 56575949, 56582621, 56582776, 56605436, 56606993]


def style_of(sub, subs):
    return subs.index(sub) if sub in subs else len(subs) - 1


def plan_dsm(tape, subs):
    seats = tape['dsm_seat'] if isinstance(tape['dsm_seat'], list) else [tape['dsm_seat']]
    return [(s, style_of(tape['sub'], subs)) for s in seats]


def plan_teams(tape, top):
    """v4: stable team style slot (DSM 0); DSM tapes also give top-team opponent seats."""
    names = {d['name']: d.get('style', d['rank']) for d in top.values()}
    if 'team_seats' in tape:
        return [(int(s), top[str(t)].get('style', top[str(t)]['rank']))
                for s, t in tape['team_seats'].items() if str(t) in top]
    seats = tape['dsm_seat'] if isinstance(tape['dsm_seat'], list) else [tape['dsm_seat']]
    out = [(s, 0) for s in seats]
    for s in (0, 1):
        if s not in seats and (tape.get('names') or [None, None])[s] in names:
            out.append((s, names[tape['names'][s]]))
    return out


def noops(state, s, a, K):
    """bool per unit action of seat s this turn: the engine's action leaves the farm, positions and private state unchanged"""
    farm = pickle.loads(pickle.dumps(state[0].observation.farms[s]))
    priv = pickle.loads(pickle.dumps(state[s].observation.private))
    step = state[0].observation.step
    day = step // 24
    ua = [a.get('farmer') or ['PASS']] + list(a.get('hands') or [])
    demand = {}
    for x in ua:
        if isinstance(x, list) and len(x) >= 2 and x[0] == 'PLANT':
            demand[x[1]] = demand.get(x[1], 0) + 1
    blocked = {c for c, n in demand.items() if n > priv['seeds'].get(c, 0)}
    snap = lambda: pickle.dumps((farm['tiles'], farm['farmer'], farm.get('hands'), priv['shed'], priv['seeds'], priv['inventories']))
    out = []
    for u, x in enumerate(ua):
        if not isinstance(x, list) or not x or x[0] in MOVES:
            out.append(False)
        else:
            if x[0] == 'PLANT' and len(x) >= 2 and x[1] in blocked:
                x = ['PASS']
            b = snap()
            K._apply_unit_action(farm, priv, u, x, 10, day, 24, 100)
            out.append(snap() == b)
            continue
        K._apply_unit_action(farm, priv, u, x, 10, day, 24, 100)      # moves still change positions for later units
    return out


def run(args):
    path, subs, top = args
    import contextlib, io
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    tape = json.load(gzip.open(path, 'rt', encoding='utf-8'))
    plan = dict(plan_teams(tape, top) if top else plan_dsm(tape, subs))
    todo = [s for s in plan if not os.path.exists(os.path.join(OUT, '%d_%d.npz' % (tape['ep'], s)))]
    if not todo:
        return []
    acts = tape['actions']
    rec = {s: dict(grid=[], glob=[], mlab=[], ut=[], units=[], ulab=[]) for s in todo}
    nfix = {s: 0 for s in todo}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        state, env = fastsim.new_state(tape['seed'], 720)
        for t in range(1, len(acts)):
            for s in todo:
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, s)))
                grid, g, units = F.encode(obs, plan[s])
                a = acts[t][s] or {}
                r = rec[s]
                row = len(r['grid'])
                r['grid'].append(grid); r['glob'].append(g.astype(np.float16))
                r['mlab'].append(F.market_labels(a.get('market')))
                ua = [a.get('farmer') or ['PASS']] + list(a.get('hands') or [])
                dead = noops(state, s, a, K) if RELABEL else []
                for u in range(len(units)):
                    x = ua[u] if u < len(ua) else ['PASS']
                    if u < len(dead) and dead[u]:
                        x = ['PASS']; nfix[s] += 1
                    r['ut'].append(row); r['units'].append(units[u])
                    r['ulab'].append(F.unit_token(x))
            for i in (0, 1):
                state[i].action = acts[t][i] or {}
            K.interpreter(state, env)
            state[0].observation.step = t
            if all(x.status != 'ACTIVE' for x in state):
                break
    money = [state[0].observation.farms[i]['money'] for i in (0, 1)]
    ok = money == tape['money']
    res = []
    for s in todo:
        r = rec[s]
        meta = dict(ep=tape['ep'], seat=s, sub=tape.get('sub') or tape.get('subs', {}).get(str(s)), style=plan[s], seed=tape['seed'], ok=ok, money=money,
                    rec=tape['money'], win=tape['money'][s] > tape['money'][1 - s], turns=len(r['grid']), units=len(r['ut']),
                    names=tape.get('names'), relabeled=nfix[s])
        if ok:
            np.savez_compressed(os.path.join(OUT, '%d_%d.npz' % (tape['ep'], s)),
                                grid=np.stack(r['grid']), glob=np.stack(r['glob']), mlab=np.stack(r['mlab']),
                                ut=np.array(r['ut'], np.int32), units=np.stack(r['units']).astype(np.int16),
                                ulab=np.array(r['ulab'], np.int8))
        res.append(meta)
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    paths = sorted(glob.glob(os.path.join(TAPES, '*.json.gz')))
    top = None
    if os.environ.get('S67_TEAMS'):
        top = json.load(open(os.path.join(ROOT, 'scratch', 'top_bc', 'top_subs.json'), encoding='utf-8'))
        paths += sorted(glob.glob(os.path.join(ROOT, 'scratch', 'top_bc', 'tapes', '*.json.gz')))
    subs = sorted(set(KNOWN) | {json.load(gzip.open(p, 'rt', encoding='utf-8')).get('sub') for p in paths if 'dsm_bc' in p})
    json.dump(subs, open(os.path.join(OUT, 'styles.json'), 'w'))
    limit = int(os.environ.get('S67_LIMIT', '0'))
    if 0 < limit < len(paths):
        paths = [paths[i] for i in np.linspace(0, len(paths) - 1, limit, dtype=int)]
    print(len(paths), 'tapes', len(subs), 'styles', flush=True)
    t0 = time.time()
    jobs = [(p, subs, top) for p in paths]
    if workers == 1:
        results = map(run, jobs)
    else:
        pool = Pool(workers)
        results = pool.imap_unordered(run, jobs)
    try:
        with open(os.path.join(OUT, 'index.jsonl'), 'a') as fo:
            for i, res in enumerate(results, 1):
                for m in res:
                    fo.write(json.dumps(m) + '\n'); fo.flush()
                    if not m['ok']:
                        print('MISMATCH', m['ep'], m['money'], m['rec'], flush=True)
                if i % 25 == 0:
                    print(i, '/', len(paths), '%.0fs' % (time.time() - t0), flush=True)
    finally:
        if workers != 1:
            pool.close()
            pool.join()


if __name__ == '__main__':
    main()
