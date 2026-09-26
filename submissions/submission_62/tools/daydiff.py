"""Day-by-day farm state of two builds in one pinned official game: money, hands, animals, crops, quadrants."""
import collections, contextlib, io, json, os, pickle, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
for d in ('submission_60', 'submission_53'):
    sys.path.insert(0, os.path.join(ROOT, 'submissions', d, 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pinned, trace_layers as T


def run(path, us, v):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    w = pinned.world_of(path, 1 - us); pinned.patch(K, dict(us=us, shops=w['shops'], spawns=w['spawns']))
    ns = {'__name__': 'a'}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(v, encoding='utf-8').read(), v, 'exec'), ns)
    ag = ns['agent']; rows = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        state, env = fastsim.new_state(w['seed'], 720)
        for t in range(1, 720):
            state[us].action = ag(pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL)))
            state[1 - us].action = w['actions'][t]; K.interpreter(state, env); state[0].observation.step = t
            if t % 24 == 23:
                f = state[0].observation.farms[us]
                c = collections.Counter((x.get('crop') or x.get('animal') or x.get('kind')) for r in f['tiles'] for x in r if isinstance(x, dict))
                rows.append((t // 24, int(f['money']), len(f['hands']), ''.join(q[0] + q[1] for q in f['unlocked_quadrants']), dict(c)))
    return rows


if __name__ == '__main__':
    ep, a, b = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    path = T.find(ep); us = json.load(open(path, encoding='utf-8'))['info']['TeamNames'].index('abozten')
    ra, rb = run(path, us, a), run(path, us, b)
    for x, y in zip(ra, rb):
        if x[0] >= 9 and (x[1:] != y[1:]):
            print('d%2d %7d %7d | h %2d %2d | %s %s' % (x[0], x[1], y[1], x[2], y[2], x[3], y[3]))
            print('      A', x[4]); print('      B', y[4])
