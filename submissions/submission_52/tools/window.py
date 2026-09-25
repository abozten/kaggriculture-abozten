"""Split the money gap of a refplan A/B file by market op:item over day windows (needs items.cash_days).

    python submissions/submission_52/tools/window.py TAG [windows=0-8,9-17,18-29]
"""
import collections, json, sys

tag = sys.argv[1]
wins = [tuple(map(int, w.split('-'))) for w in (sys.argv[2] if len(sys.argv) > 2 else '0-8,9-17,18-29').split(',')]
rows = [json.loads(l) for l in open(f'submissions/submission_52/validation/ab_{tag}.jsonl', encoding='utf-8')]
rows = [r for r in rows if 'cash_days' in r['ours'].get('items', {})]
n = len(rows)
gap = collections.defaultdict(lambda: [0.0] * len(wins))
for r in rows:
    rc, oc = r['ref']['items']['cash_days'], r['ours']['items']['cash_days']
    for k in set(rc) | set(oc):
        a, b = rc.get(k) or [0] * 30, oc.get(k) or [0] * 30
        for i, (lo, hi) in enumerate(wins):
            gap[k][i] += (sum(b[lo:hi + 1]) - sum(a[lo:hi + 1])) / n
print(f'{tag}: {n} games, ours minus ref cash per game, by window {wins}')
tot = [0.0] * len(wins)
for k, v in sorted(gap.items(), key=lambda kv: sum(kv[1])):
    if max(abs(x) for x in v) >= 100:
        print(f'   {k:24s} ' + ' '.join(f'{x:+9.0f}' for x in v) + f'   total {sum(v):+9.0f}')
    tot = [t + x for t, x in zip(tot, v)]
print(f'   {"ALL market":24s} ' + ' '.join(f'{x:+9.0f}' for x in tot))
