"""Cash ledger of one seat: SELL revenue / BUY spend by item, hires, land.
    python ledger.py EP AGENT OPP        (recorded game vs AGENT-substituted game, same seed)"""
import sys, pickle, json, gzip, contextlib, io, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'submissions/submission_53/tools')
import fastsim, gauntlet_fast
from kaggle_environments.envs.kaggriculture import kaggriculture as K


def run(seed, seat, agents=None, rec=None):
    led = collections.Counter(); units = collections.Counter()
    c0, h0, l0 = K._commit_unit, K._do_hire, K._do_buy_land
    cur = {}
    def commit(op, item, price, farm, private, mk, cap=100):
        ok = c0(op, item, price, farm, private, mk, cap)
        if ok and farm is cur['f']:
            led[(op, item)] += price if op == 'SELL' else -price; units[(op, item)] += 1
        return ok
    def hire(farm, private, bs, mult=1):
        n = farm['hires_today']; m0 = farm['money']; h0(farm, private, bs, mult)
        if farm is cur['f'] and farm['hires_today'] > n:
            led[('HIRE', '')] -= m0 - farm['money']; units[('HIRE', '')] += 1
    def land(farm, bs):
        m0 = farm['money']; l0(farm, bs)
        if farm is cur['f'] and farm['money'] < m0:
            led[('LAND', '')] -= m0 - farm['money']
    K._commit_unit, K._do_hire, K._do_buy_land = commit, hire, land
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            state, env = fastsim.new_state(seed, 720)
            for step in range(1, 720):
                for i, s in enumerate(state):
                    s.action = rec[step][i] if rec else agents[i](pickle.loads(pickle.dumps(fastsim.agent_view(state, i))))
                cur['f'] = state[0].observation.farms[seat]
                K.interpreter(state, env); state[0].observation.step = step
    finally:
        K._commit_unit, K._do_hire, K._do_buy_land = c0, h0, l0
    return led, units, [state[0].observation.farms[i]['money'] for i in (0, 1)]


if __name__ == '__main__':
    ep, agent, opp = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    t = json.load(gzip.open('scratch/dsm_bc/tapes/%d.json.gz' % ep, 'rt'))
    seat = t['dsm_seat']
    A, ua, ma = run(t['seed'], seat, rec=t['actions'])
    ag = [None, None]; ag[seat] = gauntlet_fast._agent(agent); ag[1 - seat] = gauntlet_fast._agent(opp)
    B, ub, mb = run(t['seed'], seat, agents=ag)
    print('money recorded', ma[seat], 'substituted', mb[seat], 'opp rec', ma[1 - seat], 'opp sub', mb[1 - seat])
    for k in sorted(set(A) | set(B), key=lambda k: -(abs(A[k] - B[k]))):
        if abs(A[k] - B[k]) >= 200:
            print('  %-24s rec %8.0f (%4d u)  sub %8.0f (%4d u)  diff %+8.0f' % (k, A[k], ua[k], B[k], ub[k], B[k] - A[k]))
