import collections


def quad(x, y):
    return ('N' if y < 5 else 'S') + ('W' if x < 5 else 'E')


def census(farm):
    """{quadrant: Counter(code -> tiles)}: empty, weed, 2-letter crop, or 2-letter animal/structure."""
    c = collections.defaultdict(collections.Counter)
    for y, row in enumerate(farm['tiles']):
        for x, t in enumerate(row):
            q = quad(x, y)
            if t == 'LOCKED':
                continue
            if t is None:
                c[q]['empty'] += 1
            elif t['kind'] == 'PLANT':
                c[q][t['crop'][:2]] += 1
            elif t['kind'] == 'WEED':
                c[q]['weed'] += 1
            else:
                c[q][(t.get('animal') or t['kind'])[:2]] += 1
    return c
