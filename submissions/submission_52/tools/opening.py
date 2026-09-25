"""How do the top teams fund the opening? Replay-only: per team, mean over their games of days 0..D
cash by category (sales by item, seed/animal/product buys, land, hires), land day per quadrant,
money at the start of each day and tiles in use at the end of each day by crop / animal.

    python submissions/submission_52/tools/opening.py REPLAY_DIR TEAM[,TEAM...] [D=10] [n=10]
"""
import collections, glob, json, os, statistics as S, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_53/tools')
sys.stdout.reconfigure(encoding='utf-8')


def fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def one(arg):
    path, team, D = arg
    os.chdir(ROOT); sys.path.insert(0, 'submissions/submission_53/tools')
    import anatomy
    r = json.load(open(path, encoding='utf-8'))
    k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
    st = r['steps']
    mc, _ = anatomy.market_cash(st)
    cash = collections.defaultdict(lambda: [0] * (D + 1))
    for key, (u, c) in mc[k].items():
        for d in range(D + 1):
            cash[key][d] += c[d]
            cash['u ' + key][d] += u[d]
    land = {}
    for t in range(1, (D + 1) * 24 + 1):
        f0, f1 = st[t - 1][0]['observation']['farms'][k], st[t][0]['observation']['farms'][k]
        d = (t - 1) // 24
        for q in f1['unlocked_quadrants']:
            if q not in f0['unlocked_quadrants']:
                land[q] = round(d + ((t - 1) % 24) / 24, 2)
                cash['LAND'][d] -= (1000, 2000, 4000)[len(f0['unlocked_quadrants']) - 1]
        if f1.get('hires_today', 0) > f0.get('hires_today', 0) and t % 24:
            cash['HIRES'][d] -= sum(fib(n) for n in range(f0.get('hires_today', 0), f1['hires_today']))
    money = [st[d * 24][0]['observation']['farms'][k]['money'] for d in range(D + 2)]
    use = []
    for d in range(D + 1):
        f = st[d * 24 + 23][0]['observation']['farms'][k]
        c = collections.Counter()
        for row in f['tiles']:
            for tl in row:
                if tl is None:
                    c['empty'] += 1
                elif tl == 'LOCKED':
                    pass
                elif tl.get('kind') == 'PLANT':
                    c[tl['crop'][:2]] += 1
                elif tl.get('animal'):
                    c[tl['animal'][:2]] += 1
                elif tl.get('kind') == 'WEED':
                    c['weed'] += 1
                else:
                    c['struct'] += 1
        use.append(dict(c))
    return dict(ep=os.path.basename(path), cash={kk: v for kk, v in cash.items()}, land=land, money=money, use=use,
                final=st[-1][0]['observation']['farms'][k]['money'])


def main():
    d, teams = sys.argv[1], sys.argv[2].split(',')
    D = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    for team in teams:
        paths = []
        for p in sorted(glob.glob(os.path.join(d, 'episode-*-replay.json'))):
            if any(team in t for t in json.load(open(p, encoding='utf-8'))['info']['TeamNames']):
                paths.append(p)
        paths = paths[:n]
        with ProcessPoolExecutor(6) as ex:
            rows = list(ex.map(one, [(p, team, D) for p in paths]))
        print(f'=== {team}: {len(rows)} games, final mean {S.mean(r["final"] for r in rows):.0f}')
        for q in ('NE', 'SW', 'SE'):
            ds = [r['land'].get(q) for r in rows]
            print(f'   land {q}: {ds}')
        print('   money at day start  ', [round(S.mean(r['money'][x] for r in rows)) for x in range(D + 2)])
        keys = sorted({kk for r in rows for kk in r['cash']}, key=lambda x: (x.startswith('u '), x))
        for kk in keys:
            v = [S.mean(r['cash'].get(kk, [0] * (D + 1))[x] for r in rows) for x in range(D + 1)]
            if any(abs(x) >= 0.5 for x in v):
                print(f'   {kk:24s} total {sum(v):8.0f}  by day {[round(x) for x in v]}')
        for x in range(D + 1):
            c = collections.Counter()
            for r in rows:
                c.update(r['use'][x])
            print(f'   use end day {x:2d}: ' + ' '.join(f'{kk} {v / len(rows):.1f}' for kk, v in sorted(c.items(), key=lambda z: -z[1])))


if __name__ == '__main__':
    main()
