"""Paired cash ledger: A vs OPP and B vs OPP on the same (CRN) seeds; per-item cash of both seats.
    python pledger.py A B OPP SEED[,SEED...] """
import sys, pickle, json, contextlib, io, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'submissions/submission_53/tools'); sys.path.insert(0, 'submissions/submission_58/tools')
import fastsim, gauntlet_fast, rg
from kaggle_environments.envs.kaggriculture import kaggriculture as K
rg.crn_patch()


def run(seed, agents):
    led = [collections.Counter(), collections.Counter()]; units = [collections.Counter(), collections.Counter()]
    c0, h0, l0 = K._commit_unit, K._do_hire, K._do_buy_land
    cur = {}
    def who(farm):
        return 0 if farm is cur['f'][0] else 1 if farm is cur['f'][1] else None
    def commit(op, item, price, farm, private, mk, cap=100):
        ok = c0(op, item, price, farm, private, mk, cap); w = who(farm)
        if ok and w is not None:
            led[w][(op, item)] += price if op == 'SELL' else -price; units[w][(op, item)] += 1
        return ok
    def hire(farm, private, bs, mult=1):
        n = farm['hires_today']; m0 = farm['money']; h0(farm, private, bs, mult); w = who(farm)
        if w is not None and farm['hires_today'] > n:
            led[w][('HIRE', '')] -= m0 - farm['money']; units[w][('HIRE', '')] += 1
    def land(farm, bs):
        m0 = farm['money']; l0(farm, bs); w = who(farm)
        if w is not None and farm['money'] < m0:
            led[w][('LAND', '')] -= m0 - farm['money']; units[w][('LAND', '')] += 1
    K._commit_unit, K._do_hire, K._do_buy_land = commit, hire, land
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            state, env = fastsim.new_state(seed, 720)
            for step in range(1, 720):
                for i, s in enumerate(state):
                    s.action = agents[i](pickle.loads(pickle.dumps(fastsim.agent_view(state, i))))
                cur['f'] = state[0].observation.farms
                K.interpreter(state, env); state[0].observation.step = step
    finally:
        K._commit_unit, K._do_hire, K._do_buy_land = c0, h0, l0
    return led, units, [state[0].observation.farms[i]['money'] for i in (0, 1)]


def job(args):
    a, opp, seed = args
    rg.crn_patch()
    return run(seed, [gauntlet_fast._agent(a), gauntlet_fast._agent(opp)])


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    A, B, opp = sys.argv[1:4]; seeds = [int(s) for s in sys.argv[4].split(',')]
    with ProcessPoolExecutor(11) as ex:
        ra = list(ex.map(job, [(A, opp, s) for s in seeds])); rb = list(ex.map(job, [(B, opp, s) for s in seeds]))
    n = len(seeds)
    tot = {}
    for tag, R in (('A', ra), ('B', rb)):
        for side in (0, 1):
            c = collections.Counter(); u = collections.Counter()
            for led, units, m in R:
                c.update(led[side]); u.update(units[side])
            tot[(tag, side)] = (c, u)
    print('money A', [r[2] for r in ra]); print('money B', [r[2] for r in rb])
    for side, lab in ((0, 'SELF'), (1, 'OPP')):
        ca, ua = tot[('A', side)]; cb, ub = tot[('B', side)]
        print('==', lab, 'A-B per game')
        for k in sorted(set(ca) | set(cb), key=lambda k: -abs(ca[k] - cb[k])):
            d = (ca[k] - cb[k]) / n
            if abs(d) >= 150:
                print('  %-26s A %8.0f (%5.0f u)  B %8.0f (%5.0f u)  diff %+7.0f' % (k, ca[k] / n, ua[k] / n, cb[k] / n, ub[k] / n, d))
