"""Day-by-day trace of a build vs an opponent (bare interpreter).

    python submissions/submission_67/tools/trace.py A B SEED [seat_to_trace=0]

Per day: money, units, tile composition, shed; plus the day's unit-op and market histograms for the traced seat,
and any exception the traced agent raised (the agent wrapper normally swallows them).
"""
import collections, contextlib, io, os, pickle, sys, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
import gauntlet_fast as GF  # noqa: E402
import fastsim  # noqa: E402
from kaggle_environments.envs.kaggriculture import kaggriculture as K  # noqa: E402


def main():
    a, b, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
    ts = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    ags = [GF._agent(a), GF._agent(b)]
    tr = ags[ts]
    g = tr.__globals__
    if 'act' in g:            # s67 build: call act() directly so errors surface
        tr = lambda o, c=None: g['act'](o)
        ags[ts] = tr
    state, env = fastsim.new_state(seed, 720)
    ops, mk = collections.Counter(), collections.Counter()
    for step in range(1, 720):
        for i, s in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i)))
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    s.action = ags[i](obs)
            except Exception:
                print('EXC step', step, 'seat', i, traceback.format_exc()[-600:])
                s.action = {}
            if i == ts:
                act = s.action or {}
                for u in [act.get('farmer')] + list(act.get('hands') or []):
                    if u:
                        ops[' '.join(map(str, u[:2]))] += 1
                for o in act.get('market') or []:
                    mk[' '.join(map(str, o[:2]))] += (o[2] if len(o) > 2 else 1)
        K.interpreter(state, env)
        state[0].observation.step = step
        if step % 24 == 23 or step == 719:
            o = state[0].observation
            f = o.farms[ts]
            comp = collections.Counter()
            for row in f['tiles']:
                for t in row:
                    comp['L' if t == 'LOCKED' else '.' if t is None else (t.get('crop') or t.get('animal') or t['kind'])[:4]] += 1
            shed = state[ts].observation.private['shed']
            print('d%02d money %s units %d comp %s shed %s' % (step // 24, [int(x['money']) for x in o.farms],
                  1 + len(f['hands']), dict(comp), {k: v for k, v in shed.items() if v}))
            print('     ops', dict(ops.most_common(14)))
            print('     mkt', dict(mk.most_common(12)))
            ops.clear(); mk.clear()


if __name__ == '__main__':
    main()
