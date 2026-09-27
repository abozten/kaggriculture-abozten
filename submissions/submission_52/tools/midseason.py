"""Midseason anatomy (days D0..D1) of one team's seat in replays: per item and day, units harvested,
units sold, sale cash and mean price, and the mean harvest-to-sale delay in turns (FIFO: each sold unit
is the oldest harvested one); plus herd and premium-crop tiles at the end of each day.

    python submissions/submission_52/tools/midseason.py REPLAY_DIR|FILE TEAM [D0=10] [D1=22] [n=12]

TEAM is a substring of info.TeamNames (dumpgames.py writes 'US' / 'RIVAL').
"""
import collections, glob, json, os, statistics as S, sys
from concurrent.futures import ProcessPoolExecutor

ITEMS = ('STRAWBERRY', 'EGG', 'MILK', 'WOOL', 'TOMATO', 'MELON', 'CARROT')
PRODUCT = {'GOOSE': 'EGG', 'COW': 'MILK', 'SHEEP': 'WOOL'}


def _hold(o):
    p = o.get('private') or {}
    h = collections.Counter(p.get('shed', {}))
    for x in p.get('inventories', []):
        if isinstance(x, dict):
            h.update(x)
    return h


def one(arg):
    path, team, D0, D1 = arg
    r = json.load(open(path, encoding='utf-8'))
    k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
    st = r['steps']
    T1 = min(len(st) - 1, (D1 + 1) * 24)
    harv = {it: [0] * 30 for it in ITEMS}
    sold = {it: [0] * 30 for it in ITEMS}
    cash = {it: [0.0] * 30 for it in ITEMS}
    lag = {it: [[] for _ in range(30)] for it in ITEMS}
    queue = {it: collections.deque() for it in ITEMS}      # [turn, units] harvested, not yet sold
    fert = collections.Counter()                           # FERTILIZE ops by crop (all days)
    for t in range(1, T1 + 1):
        d = (t - 1) // 24
        f0 = st[t - 1][0]['observation']['farms'][k]['tiles']
        f1 = st[t][0]['observation']['farms'][k]['tiles']
        for y in range(10):
            for x in range(10):
                a, b = f0[y][x], f1[y][x]
                if not isinstance(a, dict):
                    continue
                it = a.get('crop') if a.get('kind') == 'PLANT' else PRODUCT.get(a.get('animal'))
                if it not in harv:
                    continue
                ya = a.get('yield_units', 0) or 0
                yb = (b.get('yield_units', 0) or 0) if isinstance(b, dict) and (b.get('crop') == a.get('crop') and b.get('animal') == a.get('animal')) else 0
                if ya > yb and not (isinstance(b, dict) and b.get('kind') == 'WEED'):
                    n = ya - yb
                    harv[it][d] += n
                    queue[it].append([t, n])
        a_ = st[t][k].get('action') or {}
        f_ = st[t - 1][0]['observation']['farms'][k]
        for ui, op in enumerate([a_.get('farmer')] + list(a_.get('hands') or [])):
            if op and op[0] == 'FERTILIZE':
                pos = ([f_['farmer']] + f_['hands'])[ui] if ui <= len(f_['hands']) else None
                tl = f_['tiles'][pos[1]][pos[0]] if pos else None
                fert[tl.get('crop') if isinstance(tl, dict) else '?'] += 1
        hold0 = _hold(st[t - 1][k]['observation']); hold1 = _hold(st[t][k]['observation'])
        for it in ITEMS:
            n = hold0.get(it, 0) + (sum(q[1] for q in queue[it] if q[0] == t)) - hold1.get(it, 0)
            if n <= 0:
                continue
            sold[it][d] += n                              # premium goods only leave holdings by SELL (or overflow)
            m = n
            while m > 0 and queue[it]:
                q = queue[it][0]
                u = min(m, q[1])
                lag[it][d] += [t - q[0]] * u
                q[1] -= u; m -= u
                if q[1] == 0:
                    queue[it].popleft()
    sys.path.insert(0, 'submissions/submission_53/tools')
    import anatomy
    mc, _ = anatomy.market_cash(st)
    for it in ITEMS:
        u_c = mc[k].get('SELL:' + it)
        if u_c:
            for d in range(30):
                cash[it][d] = u_c[1][d]
    herd = []
    for d in range(D0, D1 + 1):
        f = st[min(len(st) - 1, d * 24 + 23)][0]['observation']['farms'][k]
        c = collections.Counter()
        for row in f['tiles']:
            for tl in row:
                if isinstance(tl, dict):
                    if tl.get('animal'):
                        c[tl['animal'][:2]] += 1
                    elif tl.get('kind') == 'PLANT' and tl['crop'] in ('STRAWBERRY', 'TOMATO', 'MELON', 'CARROT'):
                        c[tl['crop'][:2]] += 1
        herd.append(dict(c))
    money = [st[min(len(st) - 1, d * 24)][0]['observation']['farms'][k]['money'] for d in range(D0, D1 + 2)]
    opp = [st[min(len(st) - 1, d * 24)][0]['observation']['farms'][1 - k]['money'] for d in range(D0, D1 + 2)]
    fs = mc[k].get('SELL:FERTILIZER')
    fert['SOLD'] = sum(fs[0]) if fs else 0
    return dict(fert=dict(fert), harv=harv, sold=sold, cash=cash, lag=lag, herd=herd, money=money, opp=opp,
                final=st[-1][0]['observation']['farms'][k]['money'], ofinal=st[-1][0]['observation']['farms'][1 - k]['money'])


def main():
    src, team = sys.argv[1], sys.argv[2]
    D0 = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    D1 = int(sys.argv[4]) if len(sys.argv) > 4 else 22
    n = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    paths = [src] if src.endswith('.json') else sorted(glob.glob(os.path.join(src, 'episode-*-replay.json')))
    paths = [p for p in paths if any(team in t for t in json.load(open(p, encoding='utf-8'))['info']['TeamNames'])][:n]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(one, [(p, team, D0, D1) for p in paths]))
    N = len(rows)
    print(f'=== {team}: {N} games, final {S.mean(r["final"] for r in rows):.0f} vs opp {S.mean(r["ofinal"] for r in rows):.0f}')
    print('  money at day start ', [round(S.mean(r['money'][i] for r in rows)) for i in range(D1 - D0 + 2)])
    print('  opp money          ', [round(S.mean(r['opp'][i] for r in rows)) for i in range(D1 - D0 + 2)])
    fk = collections.Counter()
    for r in rows:
        fk.update(r['fert'])
    print('  fertilizer (season, per game): ' + ' '.join(f'{k_} {v / N:.0f}' for k_, v in sorted(fk.items())))
    for it in ITEMS:
        H = [S.mean(r['harv'][it][d] for r in rows) for d in range(D0, D1 + 1)]
        U = [S.mean(r['sold'][it][d] for r in rows) for d in range(D0, D1 + 1)]
        C = [S.mean(r['cash'][it][d] for r in rows) for d in range(D0, D1 + 1)]
        L = [x for r in rows for d in range(D0, D1 + 1) for x in r['lag'][it][d]]
        if sum(H) + sum(U) < 1:
            continue
        print(f'  {it:10s} harv {sum(H):6.0f} sold {sum(U):6.0f} cash {sum(C):7.0f} px {sum(C) / max(1, sum(U)):5.0f} '
              f'lag {S.mean(L) if L else 0:5.1f}t (med {S.median(L) if L else 0:4.0f})')
        print(f'      harv/day {[round(x) for x in H]}')
        print(f'      sold/day {[round(x) for x in U]}  px/day {[round(c / u) if u else 0 for c, u in zip(C, U)]}')
    for i, d in enumerate(range(D0, D1 + 1)):
        c = collections.Counter()
        for r in rows:
            c.update(r['herd'][i])
        print(f'  end d{d:2d}: ' + ' '.join(f'{kk} {v / N:.1f}' for kk, v in sorted(c.items())))


if __name__ == '__main__':
    main()
