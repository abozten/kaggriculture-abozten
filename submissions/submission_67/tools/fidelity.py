"""Clone fidelity: play a build in DSM's recorded worlds, in DSM's seat, against the recorded opponent tape (open loop),
and compare with DSM's own recorded game.

    python submissions/submission_67/tools/fidelity.py BUILD [N=24] [sub=newest] [workers=8]

Prints per game: DSM recorded money, clone money, first day the clone's cash is < 50% of DSM's; then means.
Rows -> submissions/submission_67/validation/fid_<BUILD>.jsonl
"""
import contextlib, glob, gzip, io, json, os, pickle, sys, time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(S67))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
TAPES = os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes')


def one(args):
    build, path = args
    import fastsim
    import gauntlet_fast as GF
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    tape = json.load(gzip.open(path, 'rt', encoding='utf-8'))
    s = tape['dsm_seat'] if isinstance(tape['dsm_seat'], int) else tape['dsm_seat'][0]
    acts = tape['actions']
    res = {}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        for mode in ('rec', 'clone'):
            ag = GF._agent(build) if mode == 'clone' else None
            state, env = fastsim.new_state(tape['seed'], 720)
            days = []
            for t in range(1, len(acts)):
                if mode == 'clone':
                    obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, s)))
                    state[s].action = ag(obs)
                else:
                    state[s].action = acts[t][s] or {}
                state[1 - s].action = acts[t][1 - s] or {}
                K.interpreter(state, env)
                state[0].observation.step = t
                if t % 24 == 23:
                    days.append(int(state[0].observation.farms[s]['money']))
                if all(x.status != 'ACTIVE' for x in state):
                    break
            m = state[0].observation.farms
            res[mode] = dict(money=int(m[s]['money']), opp=int(m[1 - s]['money']), days=days)
    div = next((d for d, (a, b) in enumerate(zip(res['rec']['days'], res['clone']['days'])) if b < 0.5 * a and a > 500), None)
    return dict(ep=tape['ep'], sub=tape['sub'], seat=s, rec=res['rec'], clone=res['clone'], div=div)


def main():
    build = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    tapes = []
    for p in sorted(glob.glob(os.path.join(TAPES, '*.json.gz'))):
        t = json.load(gzip.open(p, 'rt', encoding='utf-8'))
        tapes.append((t['sub'], t['ep'], p))
    sub = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != 'newest' else max(x[0] for x in tapes)
    pick = [p for (sb, ep, p) in tapes if sb == sub and ep % 20 == 0][:n]     # hold-out games only (train.py split)
    if len(pick) < n:
        print('only %d hold-out games for sub %d (asked for %d)' % (len(pick), sub, n), flush=True)
    out = os.path.join(S67, 'validation', 'fid_%s.jsonl' % build)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(workers) as ex, open(out, 'a') as fo:
        for r in ex.map(one, [(build, p) for p in pick]):
            rows.append(r); fo.write(json.dumps(r) + '\n'); fo.flush()
            print('%d  DSM %6d (opp %6d)  clone %6d (opp %6d)  div d%s' % (r['ep'], r['rec']['money'], r['rec']['opp'],
                  r['clone']['money'], r['clone']['opp'], r['div']), flush=True)
    import statistics as S
    print('%s sub %d n=%d  DSM %.1fk  clone %.1fk  ratio %.2f  clone margin %+.1fk (DSM %+.1fk)  %.0fs' % (
        build, sub, len(rows), S.mean(r['rec']['money'] for r in rows) / 1e3, S.mean(r['clone']['money'] for r in rows) / 1e3,
        S.mean(r['clone']['money'] for r in rows) / S.mean(r['rec']['money'] for r in rows),
        S.mean(r['clone']['money'] - r['clone']['opp'] for r in rows) / 1e3,
        S.mean(r['rec']['money'] - r['rec']['opp'] for r in rows) / 1e3, time.time() - t0))


if __name__ == '__main__':
    main()
