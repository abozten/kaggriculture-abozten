"""Per-turn anatomy of sub 58's official games, built for the clone (mirror) losses.

    python submissions/submission_62/tools/clone_anatomy.py        # -> runs/anat.jsonl (resumable)

Per episode: exact per-turn market fills for both seats (the engine's slot-by-slot, unit-by-unit
lockstep, same logic as submission_51/tools/anatomy.market_cash), the farm tile distance per day,
per-seat animals / plantings / hires / money by day.
"""
import collections, glob, json, os, sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_51', 'tools'))
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'runs', 'anat.jsonl')
DIRS = [os.path.join(ROOT, 'submissions', 'submission_58', 'runs', 'official_replays'),
        os.path.join(ROOT, 'submissions', 'submission_60', 'runs', 'official58')]
ME = 'abozten'


def sig(t):
    if t is None or t == 'LOCKED':
        return t
    return (t.get('kind'), t.get('crop') or t.get('animal'))


def market_events(st):
    """[(t, p, slot, op, item, units, cash, first_price, last_price)] for every filled order."""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    from anatomy import ITEMS, SEED_COST, ANIMAL_COST, LAND, PRODUCT_OF, _hold, _item
    ev, stats = [], collections.Counter()
    for t in range(1, len(st)):
        pvs = [st[t - 1][p]['observation'] for p in (0, 1)]; os_ = [st[t][p]['observation'] for p in (0, 1)]
        inv = dict(pvs[0]['market']['inventory'])
        queues, sell_cap, money, hires = [], [], [], []
        for p in (0, 1):
            a = st[t][p].get('action') or {}
            q = [m for m in (a.get('market') or []) if isinstance(m, list) and m][:10]
            queues.append(q)
            pv, o = pvs[p], os_[p]
            gain = collections.Counter()
            for y, row in enumerate(pv['farms'][p]['tiles']):
                for x, tp in enumerate(row):
                    it = _item(tp)
                    if it:
                        c = o['farms'][p]['tiles'][y][x]
                        cy = c.get('yield_units', 0) if _item(c) == it else 0
                        if cy < tp.get('yield_units', 0) and not (t % 24 == 0 and it in PRODUCT_OF.values()):
                            gain[it] += tp['yield_units'] - cy
            cap = {}
            for it in ITEMS:
                shed_o = ((o.get('private') or {}).get('shed', {})).get(it, 0)
                req = sum(int(m[2]) for m in q if m[0] == 'SELL' and len(m) > 2 and m[1] == it)
                if req and shed_o > 0 and t % 24:
                    cap[it] = req
                else:
                    cap[it] = max(0, _hold(pv, it) + gain[it] - _hold(o, it) + sum(int(m[2]) for m in q if m[0] == 'BUY_PRODUCT' and m[1] == it))
            sell_cap.append(cap)
            money.append(pv['farms'][p]['money']); hires.append(pv['farms'][p].get('hires_today', 0))
        start = list(money)
        for i in range(max(len(q) for q in queues) if queues else 0):
            ost = [None, None]; acc = [None, None]
            for p in (0, 1):
                if i < len(queues[p]):
                    m = queues[p][i]; op = m[0]
                    if op == 'HIRE':
                        c = K._fib(hires[p])
                        if money[p] >= c:
                            money[p] -= c; hires[p] += 1
                            ev.append((t, p, i, 'HIRE', '', 1, -c, c, c))
                    elif op == 'BUY_LAND':
                        k = len(pvs[p]['farms'][p]['unlocked_quadrants']) - 1
                        if k < 3 and money[p] >= LAND[k] and len(os_[p]['farms'][p]['unlocked_quadrants']) > k + 1:
                            money[p] -= LAND[k]
                            ev.append((t, p, i, 'BUY_LAND', '', 1, -LAND[k], LAND[k], LAND[k]))
                    elif op in ('SELL', 'BUY_PRODUCT', 'BUY_SEED', 'BUY_ANIMAL') and len(m) > 2:
                        try:
                            n = int(m[2])
                        except Exception:
                            n = 0
                        if n > 0:
                            ost[p] = [op, m[1], n]; acc[p] = [0, 0, None, None]
            while True:
                quoted = [None, None]
                for p in (0, 1):
                    s = ost[p]
                    if not s or s[2] <= 0:
                        continue
                    op, it = s[0], s[1]
                    if op == 'SELL' and it in ITEMS:
                        quoted[p] = K.market_price(it, inv[it])
                    elif op == 'BUY_PRODUCT' and it in ('WHEAT', 'FERTILIZER'):
                        quoted[p] = K.market_price(it, inv[it] - 1)
                    elif op == 'BUY_SEED' and it in SEED_COST:
                        quoted[p] = SEED_COST[it]
                    elif op == 'BUY_ANIMAL' and it in ANIMAL_COST:
                        quoted[p] = ANIMAL_COST[it]
                    else:
                        ost[p] = None
                if all(x is None for x in quoted):
                    break
                any_ok = False
                for p in (0, 1):
                    price = quoted[p]
                    if price is None:
                        continue
                    op, it = ost[p][0], ost[p][1]
                    if op == 'SELL':
                        ok = sell_cap[p].get(it, 0) > 0
                        if ok:
                            sell_cap[p][it] -= 1; money[p] += price
                            if price > 1:
                                inv[it] += 1
                    else:
                        ok = money[p] >= price
                        if ok:
                            money[p] -= price
                            if op == 'BUY_PRODUCT':
                                inv[it] -= 1
                    if ok:
                        ost[p][2] -= 1; any_ok = True
                        A = acc[p]; A[0] += 1; A[1] += price if op == 'SELL' else -price
                        A[2] = price if A[2] is None else A[2]; A[3] = price
                    else:
                        ost[p] = None
                if not any_ok:
                    break
            for p in (0, 1):
                A = acc[p]
                if A and A[0]:
                    m = queues[p][i]
                    ev.append((t, p, i, m[0], m[1], A[0], A[1], A[2], A[3]))
        for p in (0, 1):
            real = os_[p]['farms'][p]['money'] - start[p]; sim = money[p] - start[p]
            stats['turns'] += 1; stats['exact'] += real == sim; stats['abs_err'] += abs(real - sim)
            if real != sim:
                ev.append((t, p, -1, 'RESIDUAL', '', 0, real - sim, 0, 0))
    return ev, dict(stats)


def one(f):
    from anatomy import seat
    d = json.load(open(f, encoding='utf-8'))
    names = d['info']['TeamNames']; s = names.index(ME)
    st = d['steps']
    ev, stats = market_events(st)
    dist = []
    for day in range(30):
        t = min(24 * day + 23, len(st) - 1)
        o = st[t][0]['observation']
        fa, fb = o['farms'][s]['tiles'], o['farms'][1 - s]['tiles']
        dist.append(sum(sig(fa[y][x]) != sig(fb[y][x]) for y in range(10) for x in range(10)
                        if not (isinstance(fa[y][x], dict) and fa[y][x].get('kind') == 'WEED')
                        and not (isinstance(fb[y][x], dict) and fb[y][x].get('kind') == 'WEED')))
    out = dict(ep=int(os.path.basename(f).split('-')[1]), seed=d['info']['seed'], seat=s, opp=names[1 - s],
               margin=d['rewards'][s] - d['rewards'][1 - s], final=[d['rewards'][s], d['rewards'][1 - s]],
               shops=st[-1][0]['observation']['town']['unlocked_shops'], dist=dist, stats=stats,
               ev=[e for e in ev])
    for tag, p in (('us', s), ('op', 1 - s)):
        a = seat(st, p)
        out[tag] = dict(money=a['money_by_day'], hires=a['hires_by_day'], quad=a['quad_day'],
                        planted=a['planted'], placed=a['placed'], animals=a['animal_count_by_day'],
                        gathered=a['gathered'], produced=a['produced'])
    out['us_p'], out['op_p'] = s, 1 - s
    return out


if __name__ == '__main__':
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        for line in open(OUT, encoding='utf-8'):
            try:
                done.add(json.loads(line)['ep'])
            except Exception:
                pass
    fs = sorted({os.path.basename(f): f for D in DIRS for f in glob.glob(D + '/episode-*-replay.json')}.values())
    fs = [f for f in fs if int(os.path.basename(f).split('-')[1]) not in done]
    print('todo', len(fs), 'done', len(done), flush=True)
    with ProcessPoolExecutor(8) as ex, open(OUT, 'a', encoding='utf-8') as fo:
        for i, r in enumerate(ex.map(one, fs), 1):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            print(i, r['ep'], r['opp'][:16], r['margin'], 'exact %.3f' % (r['stats']['exact'] / r['stats']['turns']), flush=True)
