"""Run e2e games and save each as a replay JSON (info.TeamNames = agent labels), so replay tools
(opening.py, anatomy) work on our own games.

    python submissions/submission_52/tools/dumpgames.py OUT_DIR AGENT RIVAL SEED0 N [workers=6]

AGENT / RIVAL: e2e.py names (farm.py switches via 'sub52:K=V;...', ORACLE= supported). E2E_CRN=1 as in e2e.
Files are episode-<seed>-<seat>-replay.json; the TeamNames entries are 'US' and 'RIVAL'.
"""
import contextlib, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e

ROOT = e2e.ROOT


def job(arg):
    seed, a, b, seat, out = arg
    os.chdir(ROOT)
    for p in (os.environ.get('E2E_SRC', 'submissions/submission_52/src'), 'submissions/submission_52/tools', 'scratch/sub52'):
        if p not in sys.path:
            sys.path.insert(0, p)
    from kaggle_environments import make
    if os.environ.get('E2E_CRN', '0') == '1':
        sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
        import rg
        rg.crn_patch()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        A, _ = e2e.load(a)
        B, _ = e2e.load(b)
        env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
        kinds = [kv.split('=', 1)[1] for kv in (a.split(':', 1)[1].split(';') if ':' in a else []) if kv.startswith('ORACLE=')]
        undo = None
        if kinds:
            import oracle
            undo = oracle.install(env, seat, kinds[0].split('+'))
        try:
            env.run([A, B] if seat == 0 else [B, A])
        finally:
            if undo:
                undo()
    r = env.toJSON()
    r.setdefault('info', {})['TeamNames'] = ['US', 'RIVAL'] if seat == 0 else ['RIVAL', 'US']
    path = os.path.join(out, f'episode-{seed}-{seat}-replay.json')
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(r, fh)
    f = env.steps[-1][0].observation.farms
    return seed, seat, f[seat]['money'], f[1 - seat]['money']


def main():
    out, a, b, s0, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    workers = int(sys.argv[6]) if len(sys.argv) > 6 else 6
    os.makedirs(out, exist_ok=True)
    todo = [(s0 + 104729 * i, a, b, seat, os.path.abspath(out)) for i in range(n) for seat in (0, 1)]
    with ProcessPoolExecutor(workers) as ex:
        for r in ex.map(job, todo):
            print(*r, flush=True)


if __name__ == '__main__':
    main()
