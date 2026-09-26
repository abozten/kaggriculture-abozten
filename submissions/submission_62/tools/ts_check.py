"""Pinned official game with a ts build: tomato tiles/yield by day, telemetry, margin vs record."""
import contextlib, io, json, os, pickle, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
for d in ('submission_60', 'submission_53'):
    sys.path.insert(0, os.path.join(ROOT, 'submissions', d, 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pinned, trace_layers as T

if __name__ == '__main__':
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    v = os.path.join(HERE, 'build', sys.argv[1], 'main.py')
    for ep in map(int, sys.argv[2:]):
        path = T.find(ep); us = json.load(open(path, encoding='utf-8'))['info']['TeamNames'].index('abozten')
        w = pinned.world_of(path, 1 - us); pinned.patch(K, dict(us=us, shops=w['shops'], spawns=w['spawns']))
        ns = {'__name__': 'a'}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(open(v, encoding='utf-8').read(), v, 'exec'), ns)
        ag = ns['agent']; tom = []
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            state, env = fastsim.new_state(w['seed'], 720)
            for t in range(1, 720):
                state[us].action = ag(pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL)))
                state[1 - us].action = w['actions'][t]; K.interpreter(state, env); state[0].observation.step = t
                if t % 24 == 23 and 11 <= t // 24 <= 24:
                    f = state[0].observation.farms[us]
                    tl = [x for r in f['tiles'] for x in r if isinstance(x, dict) and x.get('crop') == 'TOMATO']
                    tom.append((t // 24, len(tl), sum(x.get('yield_units', 0) for x in tl)))
        o = state[0].observation; m = [o.farms[i]['money'] for i in (0, 1)]
        print(ep, 'margin', m[us] - m[1 - us], 'rec', w['rewards'][us] - w['rewards'][1 - us], ns['_TS_REPORT'])
        print('   (day, tomato tiles, yield on tiles)', tom)
