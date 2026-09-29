"""Gauntlet summary: per arm x opponent, and paired vs the cnn_d / cnn control (same opponent, seed, seat)."""
import collections
import json
import math
import os
import sys

RUNS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(__file__), '..', 'runs-20260928T210040Z-1-001', 'runs')
rows = [json.loads(l) for l in open(os.path.join(RUNS, 'gauntlet.jsonl'))]
bad = [r for r in rows if 'error' in r]
rows = [r for r in rows if 'error' not in r]
print('%d games, %d errored, agent exceptions %d, opponent exceptions %d' % (
    len(rows), len(bad), sum(r.get('errors', 0) for r in rows), sum(r.get('opp_errors', 0) for r in rows)))


def se_world(d):
    """std error over worlds: margins averaged over the two seats of a seed first"""
    w = collections.defaultdict(list)
    for (seed, seat), m in d.items():
        w[seed].append(m)
    v = [sum(x) / len(x) for x in w.values()]
    if len(v) < 2:
        return float('nan')
    mu = sum(v) / len(v)
    return math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1) / len(v))


M = collections.defaultdict(dict)
for r in rows:
    M[(r['arm'], r['opp'])][(r['seed'], r['seat'])] = r['me'] - r['them']
own = collections.defaultdict(list)
for r in rows:
    own[(r['arm'], r['opp'])].append((r['me'], r['them']))

print('\n%-11s %-5s %5s %6s %9s %7s %9s %9s' % ('arm', 'opp', 'games', 'wins', 'margin', '+-world', 'own', 'opp_own'))
for k in sorted(M, key=lambda k: (k[1], -sum(M[k].values()) / len(M[k]))):
    d = M[k]
    w = sum((m > 0) + 0.5 * (m == 0) for m in d.values())
    print('%-11s %-5s %5d %6.1f %+9.0f %7.0f %9.0f %9.0f' % (
        k[0], k[1], len(d), w, sum(d.values()) / len(d), se_world(d),
        sum(a for a, _ in own[k]) / len(own[k]), sum(b for _, b in own[k]) / len(own[k])))

arms = {a for a, _ in M}
for base in ('cnn_d', 'cnn'):
    if base not in arms:
        continue
    print('\npaired vs %s (same opp, seed, seat):' % base)
    for a in sorted(arms - {base}):
        for o in sorted({o for _, o in M}):
            b, x = M.get((base, o), {}), M.get((a, o), {})
            ks = set(b) & set(x)
            if not ks:
                continue
            d = {k: x[k] - b[k] for k in ks}
            print('  %-11s vs %-5s %3d games  delta %+8.0f  +-world %6.0f' % (a, o, len(d), sum(d.values()) / len(d), se_world(d)))
