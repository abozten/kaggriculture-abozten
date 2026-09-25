#!/usr/bin/env python3
"""Exact labor audit of local games: every unit-turn of both seats, classified by effect.

    python tools/labor.py OUT.jsonl JOBS.json [workers]     # JOBS: [[agentA, agentB, seed], ...]

Agents come from submission_53/tools/gauntlet.py's registry. A hook on the engine's
_apply_unit_action snapshots the unit's own tile, inventory, position and the shed before
and after, so each unit-turn is one of:
  MOVE / PASS / <OP> (it changed state) / NOOP_<OP> (silent no-op).
Each turn row: [step, seat, unit, op, class, x, y, args, harvested {item: n}] (x, y before the action).
Also logs every premium unit harvested and the step it reached the shed (by DROP/PLACE, or at
the night drop), and every committed market unit.
"""
import contextlib, copy, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, '..', '..', 'submission_53', 'tools')
MOVES = ('NORTH', 'SOUTH', 'EAST', 'WEST')


def play(job):
    a, b, seed = job
    sys.path.insert(0, G)
    import gauntlet
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    cur = {'step': 0, 'farms': None}
    turns = []          # [step, seat, unit, op, cls, x, y]
    carry = [[], []]    # per seat: [item, n, harvest_step, arrive_step, how]
    units = []          # committed market units [step, seat, op, item, price]
    open_lots = [{}, {}]  # seat -> {(unit, item): [[n, step], ...]}
    apply0, market0, eod0, commit0 = K._apply_unit_action, K._process_market, K._end_of_day, K._commit_unit

    def seat_of(farm):
        return next((k for k, f in enumerate(cur['farms'] or []) if f is farm), -1)

    def arrive(s, unit, item, n, how):
        lots = open_lots[s].get((unit, item)) or []
        while n > 0 and lots:
            q = min(n, lots[0][0])
            carry[s].append([item, q, lots[0][1], cur['step'], how])
            lots[0][0] -= q; n -= q
            if lots[0][0] == 0:
                lots.pop(0)

    def apply(farm, private, idx, action, board_size, day, tpd, shed_capacity=100):
        s = seat_of(farm)
        pos = K._farmer_position(farm, idx)
        if s < 0 or pos is None or not isinstance(action, list) or not action:
            return apply0(farm, private, idx, action, board_size, day, tpd, shed_capacity)
        op = action[0]
        inv = K._farmer_inventory(private, idx)
        before = (copy.deepcopy(farm['tiles'][pos[1]][pos[0]]), dict(inv), dict(private['shed']), tuple(pos))
        r = apply0(farm, private, idx, action, board_size, day, tpd, shed_capacity)
        pos2 = K._farmer_position(farm, idx)
        inv2 = K._farmer_inventory(private, idx)
        after = (farm['tiles'][pos[1]][pos[0]], dict(inv2), dict(private['shed']), tuple(pos2))
        if op in MOVES:
            cls = 'MOVE' if after[3] != before[3] else 'NOOP_MOVE'
        elif op == 'PASS':
            cls = 'PASS'
        else:
            cls = op if (after[0] != before[0] or after[1] != before[1] or after[2] != before[2]) else 'NOOP_' + op
        gained = {}
        if op == 'HARVEST' and cls == 'HARVEST':
            for it, n in inv2.items():
                d = n - before[1].get(it, 0)
                if d > 0:
                    gained[it] = d
                    open_lots[s].setdefault((idx, it), []).append([d, cur['step']])
        # [step, seat, unit, op, class, x, y, args, harvested {item: n}]
        turns.append([cur['step'], s, idx, op, cls, pos[0], pos[1], list(action[1:]), gained])
        if op in ('DROP', 'PLACE'):
            for it, n in before[1].items():
                d = n - inv2.get(it, 0)
                if d > 0:
                    arrive(s, idx, it, d, op)
        return r

    def market(state, env):
        cur['step'] = int(state[0].observation.get('step', 0) or 0)
        cur['farms'] = state[0].observation.farms
        return market0(state, env)

    def commit(op, item, price, farm, private, mk, shed_capacity=100):
        ok = commit0(op, item, price, farm, private, mk, shed_capacity)
        if ok:
            units.append([cur['step'], seat_of(farm), op, item, price])
        return ok

    def eod(state, env, day):
        for s in (0, 1):
            for (unit, item), lots in list(open_lots[s].items()):
                arrive(s, unit, item, sum(l[0] for l in lots), 'NIGHT')
            open_lots[s] = {}
        return eod0(state, env, day)

    K._apply_unit_action, K._process_market, K._end_of_day, K._commit_unit = apply, market, eod, commit
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            gauntlet._CACHE.clear()
            if 'sub52' in (a, b):      # sub 52's closed-loop farm.py (env switches apply)
                sys.path.insert(0, os.path.join(HERE, '..', '..', 'submission_52', 'src'))
                import importlib, farm
                importlib.reload(farm)
                gauntlet._CACHE['sub52'] = farm.agent
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            interp0 = env.interpreter

            def interp(state, env_):
                cur['farms'] = getattr(state[0].observation, 'farms', None)
                cur['step'] = int(getattr(state[0].observation, 'step', 0) or 0)
                return interp0(state, env_)
            env.interpreter = interp
            env.run([gauntlet._agent(a), gauntlet._agent(b)])
        st = env.steps
        money = [st[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
        return dict(seed=seed, names=[a, b], money=money, turns=turns, carry=carry, units=units,
                    shops=list(st[-1][0]['observation']['town']['unlocked_shops']),
                    status=[st[-1][i]['status'] for i in (0, 1)])
    except Exception:
        import traceback
        return dict(seed=seed, names=[a, b], error=traceback.format_exc()[-1500:])
    finally:
        K._apply_unit_action, K._process_market, K._end_of_day, K._commit_unit = apply0, market0, eod0, commit0


if __name__ == '__main__':
    jobs = [tuple(j) for j in json.load(open(sys.argv[2]))]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    with ProcessPoolExecutor(workers) as ex, open(sys.argv[1], 'w', encoding='utf-8') as fo:
        for r in ex.map(play, jobs):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            print(r['names'], r['seed'], r.get('money'), r.get('error', '')[-300:], flush=True)
