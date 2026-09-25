#!/usr/bin/env python3
"""Exact per-unit market log of a ladder game: replay both seats' recorded actions on the replay's seed.

    python tools/race.py OUT.jsonl REPLAY.json [REPLAY.json ...]

The engine is deterministic given the seed and both action streams, so stepping the recorded actions
reproduces the game (checked: final money must match the replay). Every committed unit is logged:
step, seat, op, item, price, order slot, and the book inventory before the unit. One jsonl row per game:
{ep, seed, names, money, match, units: [[step, seat, op, item, price, slot, inv_before], ...], drains}.
"""
import contextlib, io, json, sys


def run(path):
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    r = json.load(open(path, encoding='utf-8'))
    st = r['steps']; seed = r['info']['seed']
    units = []; cur = {'step': 0, 'farms': None, 'slot': [0, 0]}
    commit0, market0 = K._commit_unit, K._process_market

    def commit(op, item, price, farm, private, mk, shed_capacity=100):
        inv = mk['inventory'].get(item)
        ok = commit0(op, item, price, farm, private, mk, shed_capacity)
        if ok:
            pid = next((k for k, f in enumerate(cur['farms']) if f is farm), -1)
            units.append([cur['step'], pid, op, item, price, inv])
        return ok

    def market(state, env):
        cur['step'] = int(state[0].observation.get('step', 0) or 0)
        cur['farms'] = state[0].observation.farms
        return market0(state, env)

    K._commit_unit, K._process_market = commit, market
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            env.reset()
            for t in range(1, len(st)):
                env.step([st[t][0].get('action') or {}, st[t][1].get('action') or {}])
                if env.done:
                    break
        money = [env.steps[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
    finally:
        K._commit_unit, K._process_market = commit0, market0
    want = [st[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
    prices = [st[t][0]['observation']['market']['inventory'] for t in range(len(st))]
    return dict(ep=r['info']['EpisodeId'], seed=seed, names=r['info']['TeamNames'], money=want, sim_money=money,
                match=money == want, units=units, shops=st[-1][0]['observation']['town']['unlocked_shops'],
                inv=prices)


if __name__ == '__main__':
    with open(sys.argv[1], 'a', encoding='utf-8') as fo:
        for p in sys.argv[2:]:
            row = run(p)
            fo.write(json.dumps(row, ensure_ascii=False) + '\n'); fo.flush()
            print(row['ep'], row['names'], row['money'], row['sim_money'], row['match'], len(row['units']), flush=True)
