#!/usr/bin/env python3
"""Branching route gauntlet: play a world's shared prefix once, then fork every variant.

    python submissions/submission_58/tools/branch.py JOBS.json OUT.jsonl [workers=11] [crn=1]
    python submissions/submission_58/tools/branch.py --parity REF.jsonl [n_worlds=4]

JOBS: [{"opp": o, "seed": s, "seat": 0|1, "variants": [name, ...], "at": 144}, ...].
All variants are base58 with different router constants (rf<ID>: _S58_FORCE; tb_<file>:
_S58_PAIRS/_S58_STAGES), so they act identically before `at` (<= the first step whose router
decision differs). The prefix runs once with base58 code; at `at` the engine state and both agents
are cloned (each agent's module namespace, functions, classes and closures are rebuilt around
deep copies, so no mutable state is shared), the variant's constants are set and the game finishes.
Rows have rg.py's format (a, b, seed, m, shops), so e1_analyze.py reads them unchanged.
"""
import copy, contextlib, io, json, os, pickle, sys, time, traceback, types
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
AGENT_NS = '__agent__'


# ------------------------------------------------------------------ namespace cloning
def _func_copy(f, memo):
    g = f.__globals__
    if g.get('__name__') != AGENT_NS:
        return f                       # stdlib / engine function: shared
    g2 = memo.get(id(g))
    fill = g2 is None
    if fill:
        g2 = {}
        memo[id(g)] = g2
    cells = tuple(types.CellType() for _ in f.__closure__) if f.__closure__ else None
    nf = types.FunctionType(f.__code__, g2, f.__name__, None, cells)
    memo[id(f)] = nf
    nf.__defaults__ = copy.deepcopy(f.__defaults__, memo)
    nf.__kwdefaults__ = copy.deepcopy(f.__kwdefaults__, memo)
    nf.__qualname__ = f.__qualname__
    nf.__dict__.update(copy.deepcopy(f.__dict__, memo))
    if cells:
        for c, c0 in zip(cells, f.__closure__):
            try:
                v = c0.cell_contents
            except ValueError:
                continue               # empty cell
            c.cell_contents = copy.deepcopy(v, memo)
    if fill:
        for k, v in list(g.items()):
            g2[k] = copy.deepcopy(v, memo)
    return nf


def _type_copy(t, memo):
    d = t.__dict__
    own = any(isinstance(v, types.FunctionType) and v.__globals__.get('__name__') == AGENT_NS for v in d.values())
    if not own:
        return t
    nt = type(t.__name__, tuple(copy.deepcopy(b, memo) for b in t.__bases__), {})
    memo[id(t)] = nt
    for k, v in d.items():
        if k in ('__dict__', '__weakref__'):
            continue
        setattr(nt, k, copy.deepcopy(v, memo))
    nt.__qualname__ = t.__qualname__
    return nt


def _method_copy(m, memo):
    return types.MethodType(copy.deepcopy(m.__func__, memo), copy.deepcopy(m.__self__, memo))


copy._deepcopy_dispatch[staticmethod] = lambda s, memo: staticmethod(copy.deepcopy(s.__func__, memo))
copy._deepcopy_dispatch[classmethod] = lambda s, memo: classmethod(copy.deepcopy(s.__func__, memo))
copy._deepcopy_dispatch[property] = lambda p, memo: property(*(copy.deepcopy(f, memo) for f in (p.fget, p.fset, p.fdel)), p.__doc__)
copy._deepcopy_dispatch[types.FunctionType] = _func_copy
copy._deepcopy_dispatch[type] = _type_copy
copy._deepcopy_dispatch[types.MethodType] = _method_copy
copy._deepcopy_dispatch[types.ModuleType] = lambda m, memo: m
copy._deepcopy_dispatch[types.BuiltinFunctionType] = lambda m, memo: m


def clone(obj):
    import builtins
    memo = {id(builtins.__dict__): builtins.__dict__, id(builtins): builtins}
    return copy.deepcopy(obj, memo)


# ------------------------------------------------------------------ agents
_CODE = {}


def load(name):
    """An agent exec'd into a fresh namespace marked AGENT_NS (the cloner copies those)."""
    import gauntlet
    if name not in _CODE:
        p = os.path.join(ROOT, gauntlet.AGENTS[name])
        _CODE[name] = compile(open(p, encoding='utf-8').read(), p, 'exec')
    env = {'__name__': AGENT_NS}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(_CODE[name], env)
    return [v for v in env.values() if callable(v)][-1]


def overrides(name):
    if name.startswith('x'):
        name = name[1:]                # speed-patched build: same constants
    if name == 'base58':
        return {}
    if name.startswith('rf'):
        return {'_S58_FORCE': int(name[2:])}
    if name.startswith('tb_'):
        spec = json.load(open(os.path.join(ROOT, 'submissions', 'submission_58', 'runs', name[3:] + '.json')))
        return {'_S58_PAIRS': spec.get('pairs', {}), '_S58_STAGES': spec.get('stages', [])}
    raise ValueError(name)


# ------------------------------------------------------------------ game
def run_steps(state, env, agents, s0, s1):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    for step in range(s0, s1):
        for i, s in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
            s.action = agents[i](obs)
        K.interpreter(state, env)
        state[0].observation.step = step
        if all(s.status != 'ACTIVE' for s in state):
            env.done = True
            return False
    return True


def world(job):
    import fastsim
    t0 = time.time()
    opp, seed, seat, variants, at = job['opp'], job['seed'], job['seat'], job['variants'], job.get('at', 144)
    out = []
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            me, them = load(job.get('base', 'xbase58')), load(opp)
            agents = [me, them] if seat == 0 else [them, me]
            state, env = fastsim.new_state(seed, 720)
            run_steps(state, env, agents, 1, at)
            snap = (state, env, agents)
            tp = time.time() - t0
            for v in variants:
                t1 = time.time()
                st, ev, ag = clone(snap)
                ag[seat].__globals__.update(overrides(v))
                run_steps(st, ev, ag, at, 720)
                o = st[0].observation
                m = [o.farms[0]['money'], o.farms[1]['money']]
                a, b = (v, opp) if seat == 0 else (opp, v)
                out.append(dict(a=a, b=b, seed=seed, m=m, status=['DONE', 'DONE'], shops=list(o.town['unlocked_shops']),
                                secs=round(time.time() - t1 + tp / len(variants), 1), branch=at))
    except Exception:
        out.append(dict(a=str(variants[:1]), b=opp, seed=seed, error=traceback.format_exc()[-1500:]))
    return out


def parity(ref, n_worlds):
    """Branch the first n worlds of a straight rg.py run and require equal money."""
    rows = [json.loads(l) for l in open(ref, encoding='utf-8')]
    rows = [r for r in rows if 'm' in r]
    W = {}
    for r in rows:
        seat = 0 if (r['a'] == 'base58' or r['a'].startswith('rf')) else 1
        opp = r['b'] if seat == 0 else r['a']
        v = r['a'] if seat == 0 else r['b']
        W.setdefault((r['seed'], opp, seat), {})[v] = r['m']
    keys = [k for k in W if len(W[k]) >= 2][:n_worlds]
    from rg import crn_patch
    crn_patch()
    ok = tot = 0
    for k in keys:
        vs = [v for v in W[k] if v != 'base58'][:6] + ['base58']
        t = time.time()
        res = world(dict(opp=k[1], seed=k[0], seat=k[2], variants=vs, at=144))
        for r in res:
            if 'error' in r:
                print(r['error']); continue
            v = r['a'] if k[2] == 0 else r['b']
            tot += 1; ok += r['m'] == W[k][v]
            print(k, v, 'branch', r['m'], 'straight', W[k][v], 'OK' if r['m'] == W[k][v] else 'MISMATCH', flush=True)
        print('world %.1fs for %d variants' % (time.time() - t, len(vs)), flush=True)
    print('parity %d/%d' % (ok, tot))


def init(crn):
    if crn:
        from rg import crn_patch
        crn_patch()


if __name__ == '__main__':
    if sys.argv[1] == '--parity':
        parity(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
        sys.exit()
    jobs, out = json.load(open(sys.argv[1])), sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    crn = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    done = set()
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'm' in r:
                done.add((r['a'], r['b'], r['seed']))
    todo = []
    for j in jobs:
        vs = [v for v in j['variants'] if ((v, j['opp']) if j['seat'] == 0 else (j['opp'], v)) + (j['seed'],) not in done]
        if vs:
            todo.append(dict(j, variants=vs))
    print('worlds', len(jobs), 'todo', len(todo), 'games', sum(len(j['variants']) for j in todo), 'crn', crn, flush=True)
    t0 = time.time(); n = 0
    with ProcessPoolExecutor(workers, initializer=init, initargs=(crn,)) as ex, open(out, 'a', encoding='utf-8') as fo:
        for rows in ex.map(world, todo, chunksize=1):
            for r in rows:
                r['crn'] = crn
                fo.write(json.dumps(r) + '\n')
                if 'error' in r:
                    print(r['error'], flush=True)
            fo.flush(); n += len(rows)
            print('%d games %.0fs' % (n, time.time() - t0), flush=True)
    print('done', time.time() - t0, flush=True)
