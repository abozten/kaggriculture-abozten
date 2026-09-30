"""Summarize bgauntlet rows: per (candidate, opponent), wins, seed-paired margin mean and bootstrap CI.

Usage: python experiments/sub67_mmpqbc/bgsum.py experiments/sub67_mmpqbc/bg/g1.jsonl [cand1,cand2]
"""
import json
import sys

import numpy as np

rows = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
cands = sys.argv[2].split(',') if len(sys.argv) > 2 else sorted({r['a'] for r in rows} & {r['b'] for r in rows} or {r['a'] for r in rows})
errors = sum('error' in r for r in rows)
out = {}
for r in rows:
    if 'error' in r:
        continue
    for seat, (me, opp) in enumerate([(r['a'], r['b']), (r['b'], r['a'])]):
        if me in cands and opp not in cands:
            margin = r['m'][seat] - r['m'][1 - seat]
            out.setdefault((me, opp), {}).setdefault(r['seed'], []).append((margin, r['m'][seat]))
print('rows', len(rows), 'errors', errors)
for (me, opp), by_seed in sorted(out.items()):
    games = [g for v in by_seed.values() for g in v]
    per_seed = [np.mean([m for m, _ in v]) for v in by_seed.values() if len(v) == 2]
    wins = sum((m > 0) + .5 * (m == 0) for m, _ in games)
    line = f'{me:>14} vs {opp:<10} games {len(games):3d} wins {wins:5.1f} own {np.mean([o for _, o in games]):8.0f}'
    if len(per_seed) >= 2:
        boot = np.random.default_rng(19).choice(per_seed, (10000, len(per_seed))).mean(1)
        lo, hi = np.quantile(boot, [.025, .975])
        line += f' seeds won {sum(m > 0 for m in per_seed)}/{len(per_seed)} margin {np.mean(per_seed):+7.0f} [{lo:+.0f}, {hi:+.0f}]'
    print(line)
