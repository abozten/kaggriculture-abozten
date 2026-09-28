"""End-to-end: our agents against real opponents in the Kaggle env (no forced shops, own plans).
Each (seed, agent, rival, seat) game is one row: money of both seats and the margin. Resumable.

    python submissions/submission_52/tools/e2e.py OUT.jsonl AGENTS RIVALS SEED0 N [workers=6] [both_seats=1]

AGENTS / RIVALS: comma lists; 'sub52' is farm.py (env switches apply; 'sub52:REACTOR=1;X=2' sets
SUB52_* switches for that agent only), E2E_CRN=1 pairs shops across variants; other names come from the
gauntlet registry (plus sub53 = submission_53/dist/main.py, cha22).
"""
import contextlib, importlib, io, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


_BASE_ENV = {k: v for k, v in os.environ.items() if k.startswith('SUB52_')}


def load(name):
    from gauntlet52 import gauntlet as G
    G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
    G.AGENTS.setdefault('sub53', 'submissions/submission_53/dist/main.py')
    G.AGENTS.setdefault('sub58', 'submissions/submission_58/dist/main.py')
    if name.startswith('b52/'):                 # a build under submission_52/build/<name>/main.py
        G.AGENTS.setdefault(name, 'submissions/submission_52/build/%s/main.py' % name[4:])
        G._CACHE.clear()
        return G._agent(name), None
    if name.split(':')[0].startswith('mst'):
        # 'mst58:CHAIN=2' - sub NN wrapped in the melon strike layer (src/mstrike.py, MSTRIKE_* switches)
        for kv in (name.split(':', 1)[1].split(';') if ':' in name else []):
            k, v = kv.split('=', 1)
            os.environ['MSTRIKE_' + k] = v
        import mstrike
        importlib.reload(mstrike)
        for k in [k for k in os.environ if k.startswith('MSTRIKE_')]:
            del os.environ[k]
        G._CACHE.clear()
        return mstrike.wrap(G._agent('sub' + name.split(':')[0][3:])), None
    if name.split(':')[0].startswith('hyb'):
        # 'hyb58:D=12;K=V' - rival-lineage agent (sub58 / sub66 ...) plays days 0..D-1, farm.py (switches K=V) from day D
        kv = name.split(':', 1)[1].split(';') if ':' in name else []
        D = int(next(x for x in kv if x.startswith('D='))[2:])
        rest = ';'.join(x for x in kv if not x.startswith('D='))
        fa, fmod = load('sub52:' + rest if rest else 'sub52')
        G._CACHE.clear()
        base = G._agent('sub' + name.split(':')[0][3:])

        def hyb(obs, config=None):
            return base(obs, config) if obs['step'] < D * 24 else fa(obs, config)
        return hyb, fmod
    if name.split(':')[0] == 'sub52':
        # 'sub52:SUB52_X=1;SUB52_Y=2' - a farm.py variant (switches are read at import)
        for k in [k for k in os.environ if k.startswith('SUB52_') and k not in _BASE_ENV]:
            del os.environ[k]
        os.environ.update(_BASE_ENV)
        for kv in (name.split(':', 1)[1].split(';') if ':' in name else []):
            k, v = kv.split('=', 1)
            if k == 'ORACLE':                       # engine oracle, installed by job (tools/oracle.py)
                continue
            os.environ[k if k.startswith('SUB52_') else 'SUB52_' + k] = v.replace('+', ',')   # lists: A+B
        import farm, reactor, routing
        importlib.reload(routing)                  # routing reads SUB52_HOLD / SUB52_LATE at import
        importlib.reload(reactor)
        importlib.reload(farm)
        return farm.agent, farm
    G._CACHE.clear()
    return G._agent(name), None


def job(arg):
    seed, a, b, seat = arg
    os.chdir(ROOT)
    # E2E_SRC: a snapshot of src/ (so src/ can be edited while a run is in flight)
    for p in (os.environ.get('E2E_SRC', 'submissions/submission_52/src'), 'submissions/submission_52/tools', 'scratch/sub52'):
        if p not in sys.path:
            sys.path.insert(0, p)
    t0 = time.time()
    from kaggle_environments import make
    if os.environ.get('E2E_CRN', '0') == '1':   # shops depend on the seed only (submission_58/tools/rg.py)
        sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
        import rg
        rg.crn_patch()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            A, mod = load(a)
            B, _ = load(b)
            if 'FORESIGHT=' in a:                  # foresight oracle: CRN shop sequence from the seed
                import random as _r
                sh = sorted(['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP',
                             'SMOOTHIE_SHOP', 'YARN_STORE'])
                os.environ['SUB52_FUTURE_SHOPS'] = ','.join(
                    [_r.Random((seed * 1_000_003) ^ d).choice(sh) for d in range(30) if (d + 1) % 3 == 0][:8])
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            kinds = [kv.split('=', 1)[1] for kv in (a.split(':', 1)[1].split(';') if ':' in a else [])
                     if kv.startswith('ORACLE=')]
            undo = None
            if kinds:
                import oracle
                undo = oracle.install(env, seat, kinds[0].split('+'))
            try:
                env.run([A, B] if seat == 0 else [B, A])
            finally:
                if undo:
                    undo()
        f = env.steps[-1][0].observation.farms
        st = [s.status for s in env.steps[-1]]
        me, op = f[seat]['money'], f[1 - seat]['money']
        err = None
        if mod is not None:
            F = mod._FARMS.get(seat)
            err = len(F.log.get('errors', [])) if F else -1
        r = dict(seed=seed, a=a, b=b, seat=seat, m=me, opp=op, margin=me - op, status=st, errors=err,
                 shops=list(env.steps[-1][0].observation.town['unlocked_shops']), secs=round(time.time() - t0))
        # death check: a seat whose overage bank ran out stops acting but keeps status DONE
        r['ovt'] = [round(float(env.steps[-1][i].observation.get('remainingOverageTime', -1)), 1) for i in (0, 1)]
        r['alive'] = []
        for i in (seat, 1 - seat):
            last = 0
            for t in range(len(env.steps) - 1, 0, -1):
                ac = env.steps[t][i].action or {}
                if ac.get('market') or (ac.get('farmer') and ac['farmer'][0] != 'PASS'):
                    last = t
                    break
            r['alive'].append(last)
        if os.environ.get('E2E_ITEMS', '0') == '1':   # per-item [gathered, sold, cash] for both seats
            from refplan import items
            steps = env.toJSON()['steps']
            r['items'] = [items(steps, seat), items(steps, 1 - seat)]
            for it in r['items']:
                it.pop('cash_days', None)
        return r
    except Exception:
        import traceback
        return dict(seed=seed, a=a, b=b, seat=seat, error=traceback.format_exc()[-600:])


def main():
    out, agents, rivals = sys.argv[1], sys.argv[2].split(','), sys.argv[3].split(',')
    s0, n = int(sys.argv[4]), int(sys.argv[5])
    workers = int(sys.argv[6]) if len(sys.argv) > 6 else 6
    both = (sys.argv[7] if len(sys.argv) > 7 else '1') == '1'
    done = set()
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'error' not in r:
                done.add((r['seed'], r['a'], r['b'], r['seat']))
    todo = [(s0 + 104729 * i, a, b, seat) for i in range(n) for a in agents for b in rivals
            for seat in ((0, 1) if both else (0,))]
    todo = [t for t in todo if t not in done]
    print(len(todo), 'games to run', flush=True)
    with ProcessPoolExecutor(workers) as ex, open(out, 'a', encoding='utf-8') as fo:
        for r in ex.map(job, todo):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            print(r.get('seed'), r.get('a'), r.get('b'), r.get('seat'), r.get('m'), r.get('opp'), r.get('secs'), r.get('error', '')[-200:], flush=True)


if __name__ == '__main__':
    main()
