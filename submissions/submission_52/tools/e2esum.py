"""Summarize e2e.py rows: per agent x rival mean money / margin / wins, and paired deltas vs a base.

    python submissions/submission_52/tools/e2esum.py OUT.jsonl [...] [--base sub52]
"""
import json, math, sys
from collections import defaultdict

args = [a for a in sys.argv[1:] if not a.startswith('--')]
base = sys.argv[sys.argv.index('--base') + 1] if '--base' in sys.argv else 'sub52'
args = [a for a in args if a != base]
rows = [json.loads(l) for p in args for l in open(p, encoding='utf-8')]
bad = [r for r in rows if 'error' in r or r.get('errors')]
dead = [r for r in rows if 'alive' in r and min(r['alive']) < 700]   # a seat stopped acting (overage bank ran out)
rows = [r for r in rows if 'm' in r and not r.get('errors') and not (r['m'] == 3000 and r.get('secs', 99) < 40)
        and not ('alive' in r and min(r['alive']) < 700)]
rows = list({(r['a'], r['b'], r['seed'], r['seat']): r for r in rows}.values())   # latest row per game (reruns)
print(f'{len(rows)} games, {len(bad)} with errors, {len(dead)} dead (excluded):',
      sorted({(r['a'][-30:], r['seed'], r['seat'], r['alive'][0] // 24, r['alive'][1] // 24) for r in dead}))
g = defaultdict(list)
for r in rows:
    g[(r['a'], r['b'])].append(r)


def ms(v):
    n = len(v)
    m = sum(v) / n
    se = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1) / n) if n > 1 else 0.0
    return m, se


print(f'{"agent":34s} {"rival":10s} {"n":>3s} {"money":>8s} {"rival$":>8s} {"margin":>9s} {"wins":>6s}')
for (a, b), v in sorted(g.items()):
    m, _ = ms([r['m'] for r in v]); o, _ = ms([r['opp'] for r in v]); mg, se = ms([r['margin'] for r in v])
    print(f'{a:34s} {b:10s} {len(v):3d} {m:8.0f} {o:8.0f} {mg:9.0f}±{se:5.0f} {sum(r["margin"] > 0 for r in v):3d}/{len(v)}')
idx = {(r['a'], r['b'], r['seed'], r['seat']): r for r in rows}
print(f'\npaired vs {base}: d_margin, d_own, d_rival')
for (a, b), v in sorted(g.items()):
    if a == base:
        continue
    pr = [(r, idx[(base, b, r['seed'], r['seat'])]) for r in v if (base, b, r['seed'], r['seat']) in idx]
    if len(pr) < 2:
        continue
    dm = ms([x['margin'] - y['margin'] for x, y in pr]); do = ms([x['m'] - y['m'] for x, y in pr])
    dr = ms([x['opp'] - y['opp'] for x, y in pr])
    same = sum(x['shops'] == y['shops'] for x, y in pr)
    print(f'{a:34s} {b:10s} n={len(pr):3d} dmargin {dm[0]:+8.0f}±{dm[1]:5.0f}  down {do[0]:+8.0f}  drival {dr[0]:+8.0f}  same-shops {same}/{len(pr)}')
