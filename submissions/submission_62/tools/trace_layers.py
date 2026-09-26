"""Which layer adds a given SELL?  Pinned replay of an official game with every *_PARENT layer wrapped.

    python submissions/submission_62/tools/trace_layers.py EP ITEM STEP_LO STEP_HI [variant]

Prints, for each step in range, the ITEM sell orders after each layer (inner -> outer), so the
first layer whose output contains the order is the one that added it.
"""
import contextlib, io, json, os, pickle, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_60', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pinned
import clone_anatomy as C


def find(ep):
    import glob
    for D in C.DIRS:
        p = os.path.join(D, 'episode-%d-replay.json' % ep)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(ep)


def main():
    ep, item, lo, hi = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    variant = sys.argv[5] if len(sys.argv) > 5 else 'base'
    path = find(ep)
    us = json.load(open(path, encoding='utf-8'))['info']['TeamNames'].index('abozten')
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    w = pinned.world_of(path, 1 - us)
    pinned.patch(K, dict(us=us, shops=w['shops'], spawns=w['spawns']))
    p = pinned.agent_path(variant)
    ns = {'__name__': '__agent__'}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), ns)
    log = []
    cur = {'t': -1}
    names = [k for k, v in list(ns.items()) if k.endswith('_PARENT') and callable(v)]

    def wrap(name, fn):
        def w_(*a, **k):
            act = fn(*a, **k)
            if lo <= cur['t'] <= hi:
                s = [o for o in (act or {}).get('market') or [] if o and o[0] == 'SELL' and o[1] == item]
                log.append((cur['t'], name, s))
            return act
        import functools
        try:
            functools.update_wrapper(w_, fn)
        except Exception:
            pass
        return w_
    for n in names:
        ns[n] = wrap(n, ns[n])
    ag = ns['agent']
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        state, env = fastsim.new_state(w['seed'], 720)
        for t in range(1, hi + 2):
            cur['t'] = t
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL))
            state[us].action = ag(obs)
            if lo <= t <= hi:
                s = [o for o in state[us].action.get('market') or [] if o and o[0] == 'SELL' and o[1] == item]
                log.append((t, 'FINAL', s))
            state[1 - us].action = w['actions'][t]
            K.interpreter(state, env); state[0].observation.step = t
    last = {}
    for t, n, s in log:
        key = json.dumps(s)
        if True:
            print('t%d d%d h%d %-22s %s' % (t, (t - 1) // 24, (t - 1) % 24, n, s))
            last[t] = key


if __name__ == '__main__':
    main()
