"""First step at which the opponent's observable farm differs from ours, per component.
    python sig.py A B SEED [steps=48] [ow=1]"""
import sys, pickle, contextlib, io
sys.path.insert(0, '.'); sys.path.insert(0, 'submissions/submission_53/tools'); sys.path.insert(0, 'submissions/submission_59/tools')
import fastsim, gauntlet_fast, ow
from kaggle_environments.envs.kaggriculture import kaggriculture as K


def tilesig(f):
    return [[(t if not isinstance(t, dict) else (t.get('kind'), t.get('crop'), t.get('animal'))) for t in row] for row in f['tiles']]


def first_diffs(a, b, seed, n=48, me=0):
    ow.patch()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ags = [gauntlet_fast._agent(a), gauntlet_fast._agent(b)]
        state, env = fastsim.new_state(seed, 720)
        first = {}
        for step in range(1, n + 1):
            for i, s in enumerate(state):
                s.action = ags[i](pickle.loads(pickle.dumps(fastsim.agent_view(state, i))))
            K.interpreter(state, env); state[0].observation.step = step
            f = state[0].observation.farms
            for k, fn in (('money', lambda x: x['money']), ('hires', lambda x: x['hires_today']),
                          ('pos', lambda x: (x['farmer'], x['hands'])), ('tiles', tilesig), ('quads', lambda x: x['unlocked_quadrants'])):
                if k not in first and fn(f[0]) != fn(f[1]):
                    first[k] = step
    return first


if __name__ == '__main__':
    print(first_diffs(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 48))
