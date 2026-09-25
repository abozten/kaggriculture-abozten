"""End-to-end: our agents against real opponents in the Kaggle env (no forced shops, own plans).
Each (seed, agent, rival, seat) game is one row: money of both seats and the margin. Resumable.

    python submissions/submission_52/tools/e2e.py OUT.jsonl AGENTS RIVALS SEED0 N [workers=6] [both_seats=1]

AGENTS / RIVALS: comma lists; 'sub52' is farm.py (env switches apply), other names come from the
gauntlet registry (plus sub53 = submission_53/dist/main.py, cha22).
"""
import contextlib, importlib, io, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def load(name):
    from gauntlet52 import gauntlet as G
    G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
    G.AGENTS.setdefault('sub53', 'submissions/submission_53/dist/main.py')
    if name == 'sub52':
        import farm
        importlib.reload(farm)
        return farm.agent, farm
    G._CACHE.clear()
    return G._agent(name), None


def job(arg):
    seed, a, b, seat = arg
    os.chdir(ROOT)
    for p in ('submissions/submission_52/src', 'submissions/submission_52/tools', 'scratch/sub52'):
        if p not in sys.path:
            sys.path.insert(0, p)
    t0 = time.time()
    from kaggle_environments import make
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            A, mod = load(a)
            B, _ = load(b)
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            env.run([A, B] if seat == 0 else [B, A])
        f = env.steps[-1][0].observation.farms
        st = [s.status for s in env.steps[-1]]
        me, op = f[seat]['money'], f[1 - seat]['money']
        err = None
        if mod is not None:
            F = mod._FARMS.get(seat)
            err = len(F.log.get('errors', [])) if F else -1
        return dict(seed=seed, a=a, b=b, seat=seat, m=me, opp=op, margin=me - op, status=st, errors=err,
                    shops=list(env.steps[-1][0].observation.town['unlocked_shops']), secs=round(time.time() - t0))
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
