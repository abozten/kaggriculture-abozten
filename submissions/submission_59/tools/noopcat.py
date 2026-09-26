"""No-op categories of CAND vs OPP (CAND seat 0, CRN): locked tile, animal op on empty structure, crop op on
empty tile, PLACE/PICKUP failures, other. python noopcat.py CAND OPP SEED[,SEED...]"""
import sys, json, pickle, collections, contextlib, io
sys.path.insert(0, 'submissions/submission_53/tools'); sys.path.insert(0, 'submissions/submission_58/tools'); sys.path.insert(0, 'submissions/submission_59/tools'); sys.path.insert(0, '.')


def one(args):
    cand, oppn, seed = args
    import rg; rg.crn_patch()
    import fastsim, gauntlet_fast, diverge as D
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    with contextlib.redirect_stdout(io.StringIO()):
        a = gauntlet_fast._agent(cand); o = gauntlet_fast._agent(oppn)
        state, env = fastsim.new_state(seed, 720)
        c = collections.Counter()
        for step in range(1, 720):
            for i, s in enumerate(state):
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i)))
                s.action = (a if i == 0 else o)(obs)
                if i == 0:
                    f = obs['farms'][0]; pos = [f['farmer']] + f['hands']
                    for x in D.failures(obs, s.action, 0):
                        if x[0] != 'unit':
                            c['nohand'] += 1; continue
                        t = f['tiles'][pos[x[1]][1]][pos[x[1]][0]]; op = x[2][0]
                        if t == 'LOCKED': k = 'locked'
                        elif op in ('FEED', 'CARE', 'COLLECT_FERTILIZER') and isinstance(t, dict) and t.get('kind') in ('COOP', 'PASTURE') and not t.get('animal'): k = 'empty_struct'
                        elif op in ('WATER', 'HARVEST', 'FERTILIZE') and t is None: k = 'empty_tile'
                        elif op in ('PLACE', 'PICKUP', 'DROP'): k = 'shed_' + op
                        else: k = 'other_' + op
                        c[k] += 1
            K.interpreter(state, env); state[0].observation.step = step
        m = [state[0].observation.farms[i]['money'] for i in (0, 1)]
    return seed, m, c


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    cand, oppn = sys.argv[1:3]; seeds = [int(x) for x in sys.argv[3].split(',')]
    tot = collections.Counter()
    with ProcessPoolExecutor(11) as ex:
        for seed, m, c in ex.map(one, [(cand, oppn, s) for s in seeds]):
            tot.update(c)
            print(seed, 'margin %+.1fk' % ((m[0] - m[1]) / 1e3), dict(c.most_common(6)), flush=True)
    print('per game', {k: round(v / len(seeds), 1) for k, v in tot.most_common()})
