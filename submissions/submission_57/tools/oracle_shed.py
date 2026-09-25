#!/usr/bin/env python3
"""Upper bound of "deliver harvests at once": engine patch for our seat only.
(sub 57 copy: + o3 = free PLACE of carried premium when the unit stands on a shed tile, o4 = within 1 step.)

    python tools/oracle_delivery.py OUT.jsonl CAND OPP1,OPP2 N_SEEDS SEED_BASE [workers]

Variants per game (same seed, same seats, same opponent):
  base  - CAND unchanged
  o1    - our HARVEST of STRAWBERRY/MILK/WOOL/EGG goes straight to the shed (capacity respected)
  o2    - o1 + sell that premium shed stock right after each town drain (hour % 4 == 1) and at hour 0
The patch never changes tile occupancy, so weeds and shop draws are identical across variants.
"""
import contextlib, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, '..', '..', 'submission_53', 'tools')
PREMIUM = ('STRAWBERRY', 'MILK', 'WOOL', 'EGG')


def play(job):
    cand, opp, seed, seat, var = job
    sys.path.insert(0, G)
    import gauntlet
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    apply0 = K._apply_unit_action
    cur = {'farms': None}

    def apply(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity=100):
        if var in ('o3', 'o4') and cur['farms'] is not None and len(cur['farms']) > seat and farm is cur['farms'][seat]:
            p = K._farmer_position(farm, idx)
            dmin = min(abs(p[0] - a) + abs(p[1] - b) for a, b in ((4, 4), (5, 4), (4, 5), (5, 5))) if p else 9
            if dmin <= (0 if var == 'o3' else 1):
                inv = K._farmer_inventory(private, idx)
                room = shed_capacity - sum(private['shed'].values())
                for it in PREMIUM:
                    q = min(inv.get(it, 0), max(0, room))
                    if q > 0:
                        inv[it] -= q
                        if inv[it] == 0:
                            del inv[it]
                        private['shed'][it] = private['shed'].get(it, 0) + q
                        room -= q
        r = apply0(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity)
        if var not in ('base', 'o3', 'o4') and isinstance(action, list) and action and action[0] == 'HARVEST' and cur['farms'] is not None \
                and len(cur['farms']) > seat and farm is cur['farms'][seat]:
            inv = K._farmer_inventory(private, idx)
            room = shed_capacity - sum(private['shed'].values())
            for it in (var.split(':')[1].split('+') if ':' in var else PREMIUM):
                q = min(inv.get(it, 0), max(0, room))
                if q > 0:
                    inv[it] -= q
                    if inv[it] == 0:
                        del inv[it]
                    private['shed'][it] = private['shed'].get(it, 0) + q
                    room -= q
        return r

    K._apply_unit_action = apply
    try:
        gauntlet._CACHE.clear()
        me = gauntlet._agent(cand)
        if var.startswith('o2'):
            base = me

            def me(obs, cfg=None):
                a = base(obs, cfg)
                h = obs['step'] % 24
                if h % 4 == 1 or h == 0:
                    a = dict(a); mk = list(a.get('market') or [])
                    have = {o[1] for o in mk if isinstance(o, list) and len(o) > 1 and o[0] == 'SELL'}
                    shed = obs['private']['shed']
                    for it in PREMIUM:
                        if it not in have and shed.get(it, 0) > 0 and len(mk) < 10:
                            mk.append(['SELL', it, int(shed[it])])
                    a['market'] = mk
                return a
        them = gauntlet._agent(opp)
        agents = [me, them] if seat == 0 else [them, me]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            interp0 = env.interpreter

            def interp(state, env_):   # exactly 2 args: the framework passes co_argcount args
                cur['farms'] = getattr(state[0].observation, 'farms', None)
                return interp0(state, env_)
            env.interpreter = interp
            env.run(agents)
        m = [env.steps[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
        return dict(cand=cand, opp=opp, seed=seed, seat=seat, var=var, own=m[seat], rival=m[1 - seat],
                    margin=m[seat] - m[1 - seat], status=[env.steps[-1][i]['status'] for i in (0, 1)])
    except Exception as e:
        import traceback
        return dict(cand=cand, opp=opp, seed=seed, seat=seat, var=var, error=traceback.format_exc()[-800:])
    finally:
        K._apply_unit_action = apply0


if __name__ == '__main__':
    out, cand, opps, n, base = sys.argv[1], sys.argv[2], sys.argv[3].split(','), int(sys.argv[4]), int(sys.argv[5])
    workers = int(sys.argv[6]) if len(sys.argv) > 6 else 11
    vars_ = sys.argv[7].split(',') if len(sys.argv) > 7 else ['base', 'o1', 'o2']
    jobs = [(cand, o, base + i, s, v) for o in opps for i in range(n) for s in (0, 1) for v in vars_]
    with ProcessPoolExecutor(workers) as ex, open(out, 'w', encoding='utf-8') as fo:
        for r in ex.map(play, jobs):
            fo.write(json.dumps(r) + '\n'); fo.flush()
    print('done', len(jobs))
