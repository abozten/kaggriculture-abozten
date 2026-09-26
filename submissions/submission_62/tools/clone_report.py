"""Clone-game margin anatomy from runs/anat.jsonl (clone_anatomy.py).

    python submissions/submission_62/tools/clone_report.py [--all]
"""
import collections, json, os, statistics as S, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREM = ('STRAWBERRY', 'MELON', 'CARROT', 'TOMATO', 'EGG', 'MILK', 'WOOL')


def load():
    rows = [json.loads(l) for l in open(os.path.join(HERE, 'runs', 'anat.jsonl'), encoding='utf-8')]
    for r in rows:
        r['clone'] = max(r['dist'][:6]) <= 1
    return rows


def cat(e):
    t, p, slot, op, it = e[:5]
    if it == 'WHEAT':
        return 'wheat'
    if it == 'FERTILIZER':
        return 'fert'
    if op == 'SELL':
        return it.lower()
    if op == 'BUY_SEED':
        return 'seeds'
    if op == 'BUY_ANIMAL':
        return 'animals'
    return op.lower()


def split(r, day_lo=0, day_hi=30):
    c = [collections.Counter(), collections.Counter()]
    for e in r['ev']:
        d = min((e[0] - 1) // 24, 29)
        if day_lo <= d < day_hi:
            c[0 if e[1] == r['us_p'] else 1][cat(e)] += e[6]
    return c


def ms(xs):
    xs = list(xs)
    if not xs:
        return '   n/a'
    m = S.mean(xs); se = S.stdev(xs) / len(xs) ** .5 if len(xs) > 1 else 0
    return '%+7.0f±%4.0f' % (m, se)


def main():
    rows = load()
    grp = rows if '--all' in sys.argv else [r for r in rows if r['clone']]
    L = [r for r in grp if r['margin'] < 0]; W = [r for r in grp if r['margin'] > 0]
    print('games %d  losses %d  wins %d' % (len(grp), len(L), len(W)))
    cats = ['wheat', 'fert'] + [x.lower() for x in PREM] + ['seeds', 'animals', 'hire', 'buy_land', 'residual']
    print('\n## Margin by category (us - rival), mean ± se per game')
    print('%-11s %13s %13s %9s' % ('category', 'losses', 'wins', 'loss sum'))
    for k in cats + ['TOTAL']:
        def v(r):
            c = split(r)
            return sum(c[0].values()) - sum(c[1].values()) if k == 'TOTAL' else c[0][k] - c[1][k]
        print('%-11s %13s %13s %9.0f' % (k, ms(v(r) for r in L), ms(v(r) for r in W), sum(v(r) for r in L)))

    print('\n## Premium items: units and price (losses)')
    print('%-11s %8s %8s %8s %8s %10s %10s' % ('item', 'u_us', 'u_op', 'p_us', 'p_op', 'vol eff', 'price eff'))
    for it in PREM:
        U = [[0, 0], [0, 0]]; tv = tp = 0
        for r in L:
            uc = [[0, 0], [0, 0]]
            for e in r['ev']:
                if e[3] == 'SELL' and e[4] == it:
                    k = 0 if e[1] == r['us_p'] else 1
                    uc[k][0] += e[5]; uc[k][1] += e[6]
            for k in (0, 1):
                U[k][0] += uc[k][0]; U[k][1] += uc[k][1]
            if uc[0][0] and uc[1][0]:
                pu, po = uc[0][1] / uc[0][0], uc[1][1] / uc[1][0]
                tv += (uc[0][0] - uc[1][0]) * (pu + po) / 2; tp += (pu - po) * (uc[0][0] + uc[1][0]) / 2
        n = len(L)
        pu = U[0][1] / max(1, U[0][0]); po = U[1][1] / max(1, U[1][0])
        print('%-11s %8.1f %8.1f %8.1f %8.1f %10.0f %10.0f' % (it, U[0][0] / n, U[1][0] / n, pu, po, tv / n, tp / n))

    print('\n## Farm divergence (tile distance, no weeds) by day, mean')
    for nm, G in (('loss', L), ('win', W)):
        print(nm, ' '.join('%4.1f' % S.mean(r['dist'][d] for r in G) for d in range(0, 30, 2)))
    for nm, G in (('loss', L), ('win', W)):
        fd = collections.Counter(next((d for d in range(30) if r['dist'][d] > 3), 99) for r in G)
        print(nm, 'first day dist>3:', sorted(fd.items()))

    print('\n## Cash margin at end of day (money_us - money_op), losses')
    for d in (5, 9, 12, 15, 18, 21, 24, 27, 29):
        xs = [r['us']['money'][d] - r['op']['money'][d] for r in L]
        ys = [r['us']['money'][d] - r['op']['money'][d] for r in W]
        print('day %2d  loss %s   win %s' % (d, ms(xs), ms(ys)))

    print('\n## Margin by phase (market cash, us - rival)')
    for lo, hi in ((0, 6), (6, 12), (12, 18), (18, 24), (24, 30)):
        def v(r):
            c = split(r, lo, hi)
            return sum(c[0].values()) - sum(c[1].values())
        print('days %2d-%2d  loss %s   win %s' % (lo, hi - 1, ms(v(r) for r in L), ms(v(r) for r in W)))

    print('\n## Per-loss top categories')
    for r in sorted(L, key=lambda r: r['margin']):
        c = split(r); dd = {k: c[0][k] - c[1][k] for k in cats}
        top = sorted(dd.items(), key=lambda kv: kv[1])[:3]
        fd = next((d for d in range(30) if r['dist'][d] > 3), None)
        print('%7.0f %-18s div@%-4s %s' % (r['margin'], r['opp'][:18], fd, '  '.join('%s %+.0f' % kv for kv in top)))


if __name__ == '__main__':
    main()
