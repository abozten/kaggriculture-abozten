"""Exact faster feat.encode for clone builds (training workers only): the per-tile grid loop becomes one array op.

patch(ns) rewrites the build's own feat module (ns['F'], source ns['_SRC']['feat']) in place; builds whose encode does
not contain the expected loop are left alone. check() verifies bit-exact grid/glob/units against the original.
"""
OLD = """    for y in range(10):
        row, orow = farm['tiles'][y], opp['tiles'][y]
        for x in range(10):
            v = tile_ints(row[x], day)
            grid[0, y, x], grid[1, y, x], grid[2, y, x], grid[3, y, x], grid[4, y, x] = v[0], v[1], v[2], v[3], v[4]
            grid[5, y, x], grid[6, y, x], grid[7, y, x], grid[8, y, x], grid[9, y, x] = v[5], v[6], v[7], v[8], v[9]
            grid[13, y, x] = v[10]
            grid[12, y, x] = tile_ints(orow[x], day)[0]
"""
NEW = """    _A = np.array([tile_ints(t, day) for row in farm['tiles'] for t in row], np.int8).reshape(10, 10, 11).transpose(2, 0, 1)
    grid[0:10] = _A[0:10]
    grid[13] = _A[10]
    grid[12] = np.array([tile_ints(t, day)[0] for row in opp['tiles'] for t in row], np.int8).reshape(10, 10)
"""
_CODE = {}


def patch(ns):
    src = (ns.get('_SRC') or {}).get('feat')
    F = ns.get('F')
    if src is None or F is None or getattr(F, '_fast', False):
        return False
    if src not in _CODE:
        _CODE[src] = compile(src.replace(OLD, NEW), 'feat_fast.py', 'exec') if src.count(OLD) == 1 else None
    if _CODE[src] is None:
        return False
    fresh = {'__name__': 'feat_fast'}
    exec(_CODE[src], fresh)
    # bind the new encode to the module's own globals (constants, tile_ints, N_STYLE ... as the build set them)
    import types
    F.encode = types.FunctionType(fresh['encode'].__code__, F.__dict__, 'encode', fresh['encode'].__defaults__)
    F._fast = True
    return True


def check(names=('s67_v2f', 's67_v3f', 's67_v4df'), seed=4242):
    import os, sys, pickle, types
    import numpy as np
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    sys.path[:0] = [os.path.join(root, 'submissions', 'submission_53', 'tools'), root]
    import gauntlet_fast as GF, fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    import time
    for n in names:
        f = GF._agent(n); o = GF._agent('cha22'); ns = f.__globals__
        old = ns['F'].encode
        assert patch(ns), n
        new = ns['F'].encode
        st, env = fastsim.new_state(seed, 720)
        bad = cnt = 0; to = tn = 0.0
        for step in range(1, 720):
            for i, s in enumerate(st):
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(st, i)))
                s.action = (f if i == 0 else o)(obs)
                if i == 0:
                    t = time.perf_counter(); a = old(obs, ns['STYLE']); to += time.perf_counter() - t
                    t = time.perf_counter(); b = new(obs, ns['STYLE']); tn += time.perf_counter() - t
                    cnt += 1
                    bad += not all(x.dtype == y.dtype and np.array_equal(x, y) for x, y in zip(a, b))
            K.interpreter(st, env); st[0].observation.step = step
            if all(s.status != 'ACTIVE' for s in st):
                break
        print(n, 'obs', cnt, 'mismatches', bad, 'old %.2f ms new %.2f ms' % (to / cnt * 1e3, tn / cnt * 1e3))


if __name__ == '__main__':
    check()
