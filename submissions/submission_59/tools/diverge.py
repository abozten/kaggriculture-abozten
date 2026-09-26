#!/usr/bin/env python3
"""Where does a replayed DSM tape break? Runs the recorded game (both recorded tapes) and the
substituted game (DSM tape via AGENT vs OPP agent) on the same seed, and lists the DSM seat's
failed actions in each: unit ops that are engine no-ops, and market orders that fill short.

    python submissions/submission_59/tools/diverge.py EP AGENT OPP [N_SHOW]
"""
import contextlib, gzip, io, json, os, pickle, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(SUB))
sys.path.insert(0, os.path.join(SUB, 'src'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
import chassis as C  # noqa


def failures(obs, act, seat):
    """Unit no-ops of act for seat given obs (pre-step)."""
    farm = obs['farms'][seat]
    pv = obs['private']
    pos = [farm['farmer']] + [list(p) for p in farm['hands']]
    units = [act.get('farmer') or ['PASS']] + list(act.get('hands') or [])
    out = []
    for i, u in enumerate(units[:len(pos)]):
        if not u or u[0] == 'PASS':
            continue
        tile = C._tile_at(farm['tiles'], pos[i])
        inv = pv['inventories'][i] if i < len(pv['inventories']) else {}
        if C._is_noop(u, tile, inv, pv['seeds'], pos[i], len(farm['tiles'])):
            out.append(('unit', i, tuple(u[:2])))
    if len(units) > len(pos) + 0:
        n_extra = sum(1 for u in units[len(pos):] if u and u[0] != 'PASS')
        if n_extra:
            out.append(('nohand', n_extra, None))
    return out


def run(seed, agents, seat, record_actions=None):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    state, env = fastsim.new_state(seed, 720)
    fails, fills = [], []
    commit0 = K._commit_unit
    cur = {'farm': None, 'n': Counter()}

    def commit(op, item, price, farm, private, mk, cap=100):
        ok = commit0(op, item, price, farm, private, mk, cap)
        if ok and farm is cur['farm']:
            cur['n'][(op, item)] += 1
        return ok
    K._commit_unit = commit
    try:
        for step in range(1, 720):
            acts = []
            for i, s in enumerate(state):
                obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i)))
                a = agents[i](obs) if record_actions is None else record_actions[step][i]
                acts.append(a)
                s.action = a
                if i == seat:
                    for f in failures(obs, a, seat):
                        fails.append((step - 1,) + f)
            cur['farm'] = state[0].observation.farms[seat]
            cur['n'] = Counter()
            money0 = cur['farm']['money']; hires0 = cur['farm']['hires_today']; q0 = len(cur['farm']['unlocked_quadrants'])
            K.interpreter(state, env)
            state[0].observation.step = step
            want = Counter()
            for o in acts[seat].get('market') or []:
                if o and o[0] in ('SELL', 'BUY_SEED', 'BUY_PRODUCT', 'BUY_ANIMAL') and len(o) >= 3:
                    want[(o[0], o[1])] += int(o[2])
            nh = sum(1 for o in acts[seat].get('market') or [] if o and o[0] == 'HIRE')
            if nh:
                want[('HIRE', '')] = nh
                cur['n'][('HIRE', '')] = cur['farm']['hires_today'] - hires0 if step % 24 else nh
            for k, v in want.items():
                got = cur['n'].get(k, 0)
                if got < v and k[0] != 'SELL':
                    fills.append((step - 1, k[0], k[1], v, got, round(money0)))
            if all(s.status != 'ACTIVE' for s in state):
                break
    finally:
        K._commit_unit = commit0
    o = state[0].observation
    return fails, fills, [o.farms[i]['money'] for i in (0, 1)]


def main():
    ep, agent_name, opp = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    nshow = int(sys.argv[4]) if len(sys.argv) > 4 else 25
    seed_override = int(sys.argv[5]) if len(sys.argv) > 5 else None
    import gauntlet_fast
    sys.path.insert(0, HERE); import ow; ow.patch()
    tape = json.load(gzip.open(os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes', '%d.json.gz' % ep), 'rt'))
    seat = tape['dsm_seat'] if not isinstance(tape['dsm_seat'], list) else 0
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        f0, b0, m0 = run(tape['seed'], None, seat, tape['actions'])
        ag = [None, None]
        ag[seat] = gauntlet_fast._agent(agent_name)
        ag[1 - seat] = gauntlet_fast._agent(opp)
        f1, b1, m1 = run(seed_override or tape['seed'], ag, seat)
    print('recorded money', m0, 'tape money', tape['money'], '| substituted', m1)
    s0 = set(f0); s1 = set(f1)
    new_f = sorted(s1 - s0)
    bb0 = {(x[0], x[1], x[2]) for x in b0}
    new_b = [x for x in b1 if (x[0], x[1], x[2]) not in bb0]
    print('unit no-ops: recorded %d, substituted %d, new %d' % (len(s0), len(s1), len(new_f)))
    print('short market fills: recorded %d, substituted %d, new %d' % (len(b0), len(b1), len(new_b)))
    print('new unit no-ops by day/op:', Counter((x[0] // 24, x[3][0] if x[3] else x[1]) for x in new_f).most_common(12))
    print('new no-ops per day:', sorted(Counter(x[0] // 24 for x in new_f).items()))
    print('new short fills per day:', sorted(Counter(x[0] // 24 for x in new_b).items()))
    print('first new short fills (step, op, item, want, got, money):')
    for x in new_b[:nshow]:
        print('  d%dh%d' % (x[0] // 24, x[0] % 24), x[1:])
    print('first new unit no-ops:')
    for x in new_f[:nshow]:
        print('  d%dh%d' % (x[0] // 24, x[0] % 24), x[1:])


if __name__ == '__main__':
    main()
