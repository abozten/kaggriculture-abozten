"""Crew anatomy of one team's seat in replays (days D0..D1): how premium goods get from tiles to the shed.

Per game-average: units/day, ops per unit-turn, moves; premium pocket latency (turns a harvested unit
rides before the shed); shed deliveries per unit-day, their hour histogram and $ per delivery; trips
(turns between a unit's shed visits) with harvests and ops per trip; share of each unit's ops in its
modal quadrant; premium harvest hour. Optional: a letter strip of one day's ops per unit.

    python submissions/submission_52/tools/crewtrace.py DIR|FILE TEAM [D0=11] [D1=27] [n=12] [--strip DAY]
"""
import collections, glob, json, os, statistics as S, sys
from concurrent.futures import ProcessPoolExecutor

MOVES = {'NORTH', 'SOUTH', 'EAST', 'WEST'}
SHED = {(4, 4), (5, 4), (4, 5), (5, 5)}
PREMIUM = ('STRAWBERRY', 'MELON', 'MILK', 'WOOL', 'EGG', 'TOMATO', 'CARROT')
LET = {'HARVEST': 'H', 'WATER': 'w', 'FEED': 'F', 'CARE': 'c', 'PLANT': 'P', 'FERTILIZE': 'f', 'COLLECT_FERTILIZER': 'o',
       'DROP': 'D', 'PLACE': 'L', 'PICKUP': 'U', 'DIG': 'g', 'BUILD_COOP': 'B', 'BUILD_PASTURE': 'B', 'PASS': '.'}


def quad(p):
    return ('N' if p[1] < 5 else 'S') + ('W' if p[0] < 5 else 'E')


def one(arg):
    path, team, D0, D1, strip = arg
    r = json.load(open(path, encoding='utf-8'))
    k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
    st = r['steps']
    out = collections.Counter()
    lat_units, lat_turns = collections.Counter(), collections.Counter()
    deliv_hour = collections.Counter()
    deliv_val = []
    trips = []                 # (turns, harvests, ops)
    harv_hour = collections.Counter()
    qshare = []
    lines = {}
    sold_h = collections.defaultdict(collections.Counter)     # item -> hour -> units sold
    cash_h = collections.defaultdict(collections.Counter)
    def hold(o):
        p = o.get('private') or {}
        h = collections.Counter(p.get('shed', {}))
        for x in p.get('inventories', []):
            if isinstance(x, dict):
                h.update(x)
        return h
    for d in range(D0, D1 + 1):
        t0, t1 = d * 24 + 1, min(len(st) - 1, d * 24 + 24)
        units_ops = collections.defaultdict(list)          # unit -> [(hour, op, pos)]
        for t in range(t0, t1 + 1):
            o0 = st[t - 1][k]['observation']
            o1 = st[t][k]['observation']
            f0 = o0['farms'][k]
            pos = [tuple(f0['farmer'])] + [tuple(p) for p in f0.get('hands') or []]
            a = st[t][k].get('action') or {}
            ops = [a.get('farmer')] + list(a.get('hands') or [])
            px = o0['market']['prices']
            inv0 = (o0.get('private') or {}).get('inventories', [])
            inv1 = (o1.get('private') or {}).get('inventories', [])
            hour = (t - 1) % 24
            h0, h1 = hold(o0), hold(o1)
            for it in PREMIUM:
                gained = sum(max(0, (inv1[u] if u < len(inv1) else {}).get(it, 0) - (inv0[u] if u < len(inv0) else {}).get(it, 0)) for u in range(len(pos)))
                n_ = h0.get(it, 0) + gained - h1.get(it, 0)
                if n_ > 0:
                    sold_h[it][hour] += n_
                    cash_h[it][hour] += n_ * px.get(it, 0)
            for u, p in enumerate(pos):
                op = ops[u] if u < len(ops) and ops[u] else ['PASS']
                units_ops[u].append((hour, op[0], p))
                out['unit_turns'] += 1
                if op[0] in MOVES:
                    out['moves'] += 1
                elif op[0] != 'PASS':
                    out['ops'] += 1
                a_ = inv0[u] if u < len(inv0) else {}
                b_ = inv1[u] if u < len(inv1) else {}
                for it in PREMIUM:
                    n0, n1 = a_.get(it, 0), b_.get(it, 0)
                    lat_turns[it] += n1
                    if n1 > n0:
                        lat_units[it] += n1 - n0
                        harv_hour[hour] += n1 - n0
                if p in SHED and op[0] in ('DROP', 'PLACE') and hour < 23:
                    v = sum(max(0, a_.get(it, 0) - b_.get(it, 0)) * px.get(it, 0) for it in PREMIUM)
                    if v > 0:
                        deliv_hour[hour] += 1
                        deliv_val.append(v)
                        out['deliveries'] += 1
        for u, seq in units_ops.items():
            qs = collections.Counter(quad(p) for h, op, p in seq if op not in MOVES and op != 'PASS' and p not in SHED)
            if sum(qs.values()) >= 5:
                qshare.append(max(qs.values()) / sum(qs.values()))
            last, hv, n = None, 0, 0
            for h, op, p in seq:
                if p in SHED and op in ('DROP', 'PLACE', 'PICKUP'):
                    if last is not None:
                        trips.append((h - last, hv, n))
                    last, hv, n = h, 0, 0
                elif op not in MOVES and op != 'PASS':
                    n += 1
                    hv += op == 'HARVEST'
            if d == strip:
                lines[u] = ''.join('^' if op in MOVES and p in SHED else '-' if op in MOVES else LET.get(op, '?') for h, op, p in seq)
        out['unit_days'] += len(units_ops)
    return dict(sold_h=sold_h, cash_h=cash_h, out=out, lat_units=lat_units, lat_turns=lat_turns, deliv_hour=deliv_hour, deliv_val=deliv_val,
                trips=trips, harv_hour=harv_hour, qshare=qshare, lines=lines,
                final=st[-1][0]['observation']['farms'][k]['money'], ofinal=st[-1][0]['observation']['farms'][1 - k]['money'])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    strip = int(sys.argv[sys.argv.index('--strip') + 1]) if '--strip' in sys.argv else -1
    if strip >= 0:
        args = [a for a in args if a != str(strip)]
    src, team = args[0], args[1]
    D0 = int(args[2]) if len(args) > 2 else 11
    D1 = int(args[3]) if len(args) > 3 else 27
    n = int(args[4]) if len(args) > 4 else 12
    paths = [src] if src.endswith('.json') else sorted(glob.glob(os.path.join(src, 'episode-*-replay.json')))
    paths = [p for p in paths if any(team in t for t in json.load(open(p, encoding='utf-8'))['info']['TeamNames'])][:n]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(one, [(p, team, D0, D1, strip) for p in paths]))
    N = len(rows)
    tot = collections.Counter()
    for r in rows:
        tot.update(r['out'])
    days = D1 - D0 + 1
    print(f'=== {team}: {N} games, final {S.mean(r["final"] for r in rows):.0f} vs opp {S.mean(r["ofinal"] for r in rows):.0f}, days {D0}-{D1}')
    print(f'  units/day {tot["unit_days"] / N / days:.1f}  ops/unit-turn {tot["ops"] / tot["unit_turns"]:.2f}  '
          f'moves/unit-turn {tot["moves"] / tot["unit_turns"]:.2f}  premium deliveries/unit-day {tot["deliveries"] / tot["unit_days"]:.2f}')
    lu, lt = collections.Counter(), collections.Counter()
    for r in rows:
        lu.update(r['lat_units']); lt.update(r['lat_turns'])
    print('  pocket latency (turns): ' + '  '.join(f'{it[:5]} {lt[it] / lu[it]:.1f}' for it in PREMIUM if lu[it]))
    dv = [v for r in rows for v in r['deliv_val']]
    if dv:
        print(f'  $ per premium delivery: mean {S.mean(dv):.0f} median {S.median(dv):.0f}')
    dh, hh = collections.Counter(), collections.Counter()
    for r in rows:
        dh.update(r['deliv_hour']); hh.update(r['harv_hour'])
    print('  deliveries by hour  ' + ' '.join(f'{dh[h] / N / days:4.1f}' for h in range(24)))
    print('  harvests by hour    ' + ' '.join(f'{hh[h] / N / days:4.0f}' for h in range(24)))
    for it in PREMIUM:
        su, sc = collections.Counter(), collections.Counter()
        for r in rows:
            su.update(r['sold_h'].get(it, {})); sc.update(r['cash_h'].get(it, {}))
        if sum(su.values()) < N:
            continue
        tu = sum(su.values())
        print(f'  sold {it[:5]:5s} {tu / N:5.0f}/g px {sum(sc.values()) / tu:5.0f}  share by hour ' +
              ' '.join(f'{100 * su[h] / tu:3.0f}' for h in range(24)))
    tr = [x for r in rows for x in r['trips']]
    if tr:
        print(f'  trips between shed visits: n/unit-day {len(tr) / tot["unit_days"]:.2f}  turns {S.mean(x[0] for x in tr):.1f} '
              f'(med {S.median(x[0] for x in tr)})  harvests {S.mean(x[1] for x in tr):.1f}  ops {S.mean(x[2] for x in tr):.1f}')
    qs = [x for r in rows for x in r['qshare']]
    if qs:
        print(f'  ops in modal quadrant: {S.mean(qs):.0%}')
    if rows and rows[0]['lines']:
        print(f'  day strip (game 1): H harvest w water F feed c care f fert o collect D drop L place U pickup P plant - move ^ move from shed')
        for u, s in sorted(rows[0]['lines'].items()):
            print(f'    u{u:<2d} {s}')


if __name__ == '__main__':
    main()
