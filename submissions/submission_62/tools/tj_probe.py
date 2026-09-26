"""Gate inputs of the day-18 tomato decision (step 432) in a pinned official game."""
import contextlib, io, json, os, pickle, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_60', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pinned, trace_layers


def probe(ep, variant):
    path = trace_layers.find(ep)
    us = json.load(open(path, encoding='utf-8'))['info']['TeamNames'].index('abozten')
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    w = pinned.world_of(path, 1 - us)
    pinned.patch(K, dict(us=us, shops=w['shops'], spawns=w['spawns']))
    ns = {'__name__': '__agent__'}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(variant, encoding='utf-8').read(), variant, 'exec'), ns)
    ag = ns['agent']
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        state, env = fastsim.new_state(w['seed'], 720)
        for t in range(1, 434):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL))
            if t == 433:
                o = obs
            state[us].action = ag(obs)
            state[1 - us].action = w['actions'][t]
            K.interpreter(state, env); state[0].observation.step = t
    f = o['farms'][us]
    locked = all(f['tiles'][y][x] == 'LOCKED' for y in (5, 6) for x in range(5, 10))
    rep = ns['_CXTB_REPORT']
    return dict(ep=ep, step=o['step'], money=f['money'], quads=f['unlocked_quadrants'], se_locked=locked,
                rev=round(ns['_cxtb_expected_revenue'](o)), dmg=round(ns['_tj_damage'](o)) if '_tj_damage' in ns else None,
                feats=rep.get('cxtb_features'), tj=rep.get('tj_damage'))


if __name__ == '__main__':
    v = os.path.join(HERE, 'build', 'tj', 'main.py')
    for ep in map(int, sys.argv[1:]):
        print(json.dumps(probe(ep, v)), flush=True)
