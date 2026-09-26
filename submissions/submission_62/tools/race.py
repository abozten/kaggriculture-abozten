"""Intra-day sale race: per (game, item, day) where both seats sell >= MIN units, the hour of each
seat's first big lot (>= LOT units) and the per-day cash difference, split by who went first."""
import collections, json, os, statistics as S, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clone_report import load, split
MIN, LOT = 8, 6
ITEMS = ('WOOL', 'MILK', 'STRAWBERRY', 'MELON', 'EGG', 'CARROT', 'TOMATO', 'FERTILIZER')


def races(r, it):
    D = collections.defaultdict(lambda: [[0, 0, None], [0, 0, None]])
    for e in r['ev']:
        if e[3] == 'SELL' and e[4] == it:
            k = 0 if e[1] == r['us_p'] else 1; day = (e[0] - 1) // 24; h = (e[0] - 1) % 24
            x = D[day][k]; x[0] += e[5]; x[1] += e[6]
            if e[5] >= LOT and x[2] is None:
                x[2] = h
    for day, (a, b) in sorted(D.items()):
        if a[0] >= MIN and b[0] >= MIN and a[2] is not None and b[2] is not None:
            yield day, a, b


def main(group):
    rows = [r for r in load() if group(r)]
    print('%-11s %6s %6s %6s | %9s %9s %9s | %s' % ('item', 'usfirst', 'opfirst', 'tie', '$ usfirst', '$ opfirst', '$ tie', 'median lead hour us/op'))
    for it in ITEMS:
        c = collections.Counter(); v = collections.defaultdict(float); hu = []; ho = []
        for r in rows:
            for day, a, b in races(r, it):
                k = 'us' if a[2] < b[2] else 'op' if b[2] < a[2] else 'tie'
                c[k] += 1; v[k] += a[1] - b[1]; hu.append(a[2]); ho.append(b[2])
        if sum(c.values()):
            n = len(rows)
            print('%-11s %6d %6d %6d | %+9.0f %+9.0f %+9.0f | %s/%s   (per game $: %+.0f)' % (
                it, c['us'], c['op'], c['tie'], v['us'] / n, v['op'] / n, v['tie'] / n, S.median(hu), S.median(ho), sum(v.values()) / n))


if __name__ == '__main__':
    for nm, g in (('pure mirror', lambda r: r['clone'] and max(r['dist']) <= 3),
                  ('all clone', lambda r: r['clone']), ('non-clone', lambda r: not r['clone'])):
        print('==', nm); main(g)
