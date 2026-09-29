"""Summarize runs2/gauntlet.jsonl: per arm x opp win%, margin, per-world SE; paired deltas vs vit and vit2@mmpq."""
import json
import os

import numpy as np
import pandas as pd

RUNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'runs2-20260929T142659Z-1-001', 'runs2')
g = pd.DataFrame([r for r in map(json.loads, open(os.path.join(RUNS, 'gauntlet.jsonl'))) if 'error' not in r])
g['margin'] = g['me'] - g['them']
g['win'] = (g['margin'] > 0) + 0.5 * (g['margin'] == 0)
out = []
for (a, o), d in g.groupby(['arm', 'opp']):
    w = d.groupby('seed')['margin'].mean()
    out.append(dict(arm=a, opp=o, games=len(d), win_pct=100 * d['win'].mean(), margin=d['margin'].mean(),
                    se=w.std(ddof=1) / np.sqrt(len(w)), own=d['me'].mean(), opp_own=d['them'].mean(),
                    ms_max=d['ms_max'].max()))
pd.set_option('display.width', 200)
print(pd.DataFrame(out).sort_values(['opp', 'margin'], ascending=[True, False]).round(0).to_string(index=False))

for base in ('vit', 'vit2@mmpq'):
    b = g[g.arm == base].set_index(['opp', 'seed', 'seat'])['margin']
    pr = []
    for a, d in g[g.arm != base].groupby('arm'):
        dd = (d.set_index(['opp', 'seed', 'seat'])['margin'] - b).dropna()
        w = dd.groupby(level=['opp', 'seed']).mean()
        pr.append(dict(arm=a, paired=len(dd), delta=dd.mean(), se=w.std(ddof=1) / np.sqrt(len(w)),
                       worlds_up=int((w > 0).sum()), worlds_down=int((w < 0).sum())))
    print('\npaired vs', base)
    print(pd.DataFrame(pr).sort_values('delta', ascending=False).round(0).to_string(index=False))
