"""Reference-plan test: run sub 52's executor on a top team's own farm plan, in that game's world.

    python submissions/submission_52/tools/refplan.py REPLAY_DIR TEAM [n_games=4] [rival=cha22] [workers]

For each replay seat of TEAM: the plan it executed (tapeplan.plan_from_steps: land days, animals
placed per day, strawberry/melon/tomato plantings per day, carrot share) is handed to farm.py, which
plays it on the replay's seed with the town forced to the replay's exact shop sequence, against a
stand-in rival. Reports our money vs the team's, the labor yardstick on days 11-27 (ops/unit-turn,
moves/op, idle/day, units/day), and plan fulfilment (animals placed, premium plantings) vs the plan.
"""
import collections, contextlib, glob, importlib, io, json, os, sys, time, types
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
MOVES = {'NORTH', 'SOUTH', 'EAST', 'WEST'}


def _ns(st):
    """Replay steps (dicts) -> the attribute view plan_from_steps expects."""
    return [[types.SimpleNamespace(observation=types.SimpleNamespace(farms=s[0]['observation']['farms']))] * 2 for s in st]


def force_shops(K, shops):
    orig = K._end_of_day

    def eod(state, env, day):
        town = state[0].observation.town
        before = len(town['unlocked_shops'])
        orig(state, env, day)
        n = len(town['unlocked_shops'])
        if n > before and n - 1 < len(shops):
            town['unlocked_shops'][-1] = shops[n - 1]
    K._end_of_day = eod


def fulfilment(st, seat=0):
    """Animals placed and premium crops planted over the season (distinct tiles/animals)."""
    seen = set(); c = collections.Counter()
    for t in range(23, len(st), 24):
        f = st[t][0]['observation']['farms'][seat] if isinstance(st[t][0], dict) else st[t][0].observation.farms[seat]
        for y, row in enumerate(f['tiles']):
            for x, tl in enumerate(row):
                if isinstance(tl, dict) and tl.get('animal'):
                    k = ('A', x, y, tl['animal'], tl['placed_day'])
                    if k not in seen:
                        seen.add(k); c[tl['animal']] += 1
                elif isinstance(tl, dict) and tl.get('kind') == 'PLANT' and tl['crop'] in ('STRAWBERRY', 'MELON', 'TOMATO'):
                    k = ('P', x, y, tl['crop'], tl['planted_day'])
                    if k not in seen:
                        seen.add(k); c[tl['crop']] += 1
    return dict(c)


def labor(st, seat):
    a = collections.Counter()
    for i in range(11 * 24, 28 * 24):
        prev = st[i][0]['observation']['farms'][seat]
        act = st[i + 1][seat].get('action') or {}
        units = [act.get('farmer') or ['PASS']] + list(act.get('hands') or [])
        n = 1 + len(prev['hands'])
        if i % 24 == 2:
            a['units'] += n
        for u in units[:n]:
            op = (u or ['PASS'])[0]
            a['turns'] += 1
            a['moves' if op in MOVES else 'pass' if op == 'PASS' else 'ops'] += 1
    return dict(eff=round(a['ops'] / a['turns'], 3), mpo=round(a['moves'] / max(1, a['ops']), 2),
                idle=round(a['pass'] / 17, 1), units=round(a['units'] / 17, 1))


def items(st, seat):
    """{item: [gathered units, sold units, revenue]} with exact lockstep repricing (sub 53 anatomy)."""
    sys.path.insert(0, 'submissions/submission_53/tools')
    import anatomy
    a = anatomy.seat(st, seat)
    mc, _ = anatomy.market_cash(st)
    out = {}
    for it in ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER'):
        u, c = mc[seat].get('SELL:' + it, [[0], [0]])
        bu, bc = mc[seat].get('BUY_PRODUCT:' + it, [[0], [0]])
        out[it] = [sum(a['gathered'].get(it, [0])), sum(u), round(sum(c) + sum(bc))]
    out['hires'] = sum(a['hires_by_day'])
    out['cash_days'] = {k: [round(x) for x in c] for k, (u, c) in mc[seat].items()}   # per-day cash by market op:item
    fib = [1, 1]
    while len(fib) < 40:
        fib.append(fib[-1] + fib[-2])
    out['cash_days']['HIRES'] = [-sum(fib[:n]) for n in a['hires_by_day']]      # fib(k) for the k-th hire of the day
    return out


def production(st, seat):
    """Why output differs: tile-days by use (days 6-28 end-of-day), wheat/carrot harvests and mean yield,
    wheat plantings, animal-days fed / cared, units gained per animal production."""
    c = collections.Counter()
    for d in range(6, 29):
        f = st[d * 24 + 23][0]['observation']['farms'][seat]
        for q in f['unlocked_quadrants']:
            c.setdefault('land_' + q, d)
        for row in f['tiles']:
            for tl in row:
                if tl == 'LOCKED':
                    c['td_locked'] += 1
                    continue
                if tl is None:
                    c['td_empty'] += 1
                elif tl.get('kind') == 'WEED':
                    c['td_weed'] += 1
                elif tl.get('kind') == 'PLANT':
                    c['td_' + tl['crop'][:2]] += 1
                    if not tl.get('watered_today'):
                        c['unwatered_' + tl['crop'][:2]] += 1
                elif tl.get('animal'):
                    c['ad_' + tl['animal'][:2]] += 1
                    c['fed_' + tl['animal'][:2]] += bool(tl.get('fed_today'))
                    c['care_' + tl['animal'][:2]] += bool(tl.get('cared_today'))
                else:
                    c['td_struct'] += 1
    for t in range(1, len(st) - 1):
        f0 = st[t - 1][0]['observation']['farms'][seat]
        act = st[t][seat].get('action') or {}
        pos = [f0['farmer']] + list(f0['hands'])
        for u, p in zip([act.get('farmer')] + list(act.get('hands') or []), pos):
            if not u:
                continue
            tl = f0['tiles'][p[1]][p[0]]
            if u[0] == 'HARVEST' and isinstance(tl, dict) and tl.get('kind') == 'PLANT' and tl['crop'] in ('WHEAT', 'CARROT') and tl.get('yield_units', 0) > 0:
                c['harv_' + tl['crop'][:2]] += 1; c['hy_' + tl['crop'][:2]] += tl['yield_units']
            if u[0] == 'PLANT' and len(u) > 1 and tl is None:
                c['plant_' + u[1][:2]] += 1
            if u[0] == 'FERTILIZE' and isinstance(tl, dict) and tl.get('kind') == 'PLANT':
                c['fert_' + tl['crop'][:2]] += 1
    return dict(c)


def job(arg):
    path, team, rival = arg
    os.chdir(ROOT)
    sys.path.insert(0, 'submissions/submission_52/src'); sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52')
    t0 = time.time()
    r = json.load(open(path, encoding='utf-8'))
    names = r['info']['TeamNames']; k = next(i for i, n in enumerate(names) if team in n)
    st = r['steps']
    seed = r['info']['seed']; shops = list(st[-1][0]['observation']['town']['unlocked_shops'])
    from tapeplan import plan_from_steps
    plan = plan_from_steps(_ns(st), seat=k)
    ref = dict(money=st[-1][0]['observation']['farms'][k]['money'], opp=st[-1][0]['observation']['farms'][1 - k]['money'],
               labor=labor(st, k), got=fulfilment(st, k), items=items(st, k), prod=production(st, k),
               money_by_day=[st[d * 24][0]['observation']['farms'][k]['money'] for d in range(0, 30, 3)])
    from gauntlet52 import gauntlet as G
    G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
    from kaggle_environments import make
    import kaggle_environments.envs.kaggriculture.kaggriculture as K
    force_shops(K, shops)
    out = {}
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            os.environ['SUB52_LIBRARY_EXCLUDE'] = os.path.basename(path)     # never choose this game's own plan
            import farm; importlib.reload(farm)
            if os.environ.get('REFPLAN_PLAN', 'own') == 'own':
                farm.PLAN = plan
            G._CACHE.clear()
            env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
            env.run([farm.agent, G._agent(rival)])
        s2 = json.loads(json.dumps(env.toJSON()))['steps']
        F = farm._FARMS.get(0)
        out = dict(chosen=(F.log.get('chosen') if F else None), money=s2[-1][0]['observation']['farms'][0]['money'], opp=s2[-1][0]['observation']['farms'][1]['money'],
                   labor=labor(s2, 0), got=fulfilment(s2, 0), items=items(s2, 0), prod=production(s2, 0), errors=len(F.log.get('errors', [])) if F else -1,
                   money_by_day=[s2[d * 24][0]['observation']['farms'][0]['money'] for d in range(0, 30, 3)])
    except Exception:
        import traceback
        out = dict(error=traceback.format_exc()[-800:])
    return dict(ep=os.path.basename(path), team=names[k], seed=seed, shops=shops[:4], plan=plan, ref=ref, ours=out,
                secs=round(time.time() - t0))


def main():
    d, team = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    rival = sys.argv[4] if len(sys.argv) > 4 else 'cha22'
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    paths = []
    for p in sorted(glob.glob(os.path.join(d, 'episode-*-replay.json'))):
        info = json.load(open(p, encoding='utf-8'))['info']
        if any(team in t for t in info['TeamNames']):
            paths.append(p)
        if len(paths) >= n:
            break
    out = os.environ.get('REFPLAN_OUT') or os.path.join(ROOT, 'submissions/submission_52/validation', f'refplan_{team.split()[0]}.jsonl')
    with ProcessPoolExecutor(workers) as ex, open(out, 'a', encoding='utf-8') as fo:
        for res in ex.map(job, [(p, team, rival) for p in paths]):
            fo.write(json.dumps(res, ensure_ascii=False) + '\n')
            o = res['ours']
            if 'error' in o:
                print(res['ep'], 'ERROR', o['error'][-400:]); continue
            print(f"{res['ep']} {res['shops'][:2]}  {res['team'][:10]} ${res['ref']['money']:.0f} (opp {res['ref']['opp']:.0f}) labor {res['ref']['labor']} got {res['ref']['got']}")
            print(f"{'':30s} sub52 ${o['money']:.0f} (cha22 {o['opp']:.0f}) labor {o['labor']} got {o['got']} errors {o['errors']}  {res['secs']}s")
            print(f"{'':30s} money by day 0,3..27  ref {[round(x) for x in res['ref']['money_by_day']]}")
            print(f"{'':30s}                      sub52 {[round(x) for x in o['money_by_day']]}")
            ri, oi = res['ref']['items'], o['items']
            print(f"{'':30s} item: gathered/sold/net$ ref -> sub52   hires {ri['hires']} -> {oi['hires']}")
            for it in ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER'):
                print(f"{'':34s}{it:10s} {ri[it]} -> {oi[it]}   d$ {oi[it][2] - ri[it][2]:+d}")


if __name__ == '__main__':
    main()
