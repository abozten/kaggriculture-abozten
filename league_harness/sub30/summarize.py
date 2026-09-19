"""Summarize wins, ties, paired flips, and runtime without implying ladder Elo."""
from collections import defaultdict
import json
from pathlib import Path
import sys

for filename in sys.argv[1:]:
    groups=defaultdict(dict)
    for line in Path(filename).read_text().splitlines():
        r=json.loads(line)
        key=r.get('replay') or (r['opponent'],r['seed'],r['seat'])
        groups[r['candidate']][str(key)]=r
    baseline=groups.get('submission_29') or next(iter(groups.values()))
    print(Path(filename).name)
    for name,group in groups.items():
        rows=list(group.values());n=len(rows)
        wins=sum(r['margin']>0 for r in rows);ties=sum(r['margin']==0 for r in rows)
        paired=[k for k in group if k in baseline]
        up=sum(group[k]['margin']>0>baseline[k]['margin'] for k in paired)
        down=sum(group[k]['margin']<0<baseline[k]['margin'] for k in paired)
        points=lambda m:1 if m>0 else .5 if m==0 else 0
        delta=sum(points(group[k]['margin'])-points(baseline[k]['margin']) for k in paired)
        print(name,dict(games=n,wins=wins,ties=ties,losses=n-wins-ties,
              mean_margin=round(sum(r['margin'] for r in rows)/n),recovered=up,regressed=down,
              paired_points_delta=delta,errors=sum(bool(r['errors']) for r in rows),
              fidelity_failures=sum(bool(r['fidelity_mismatches']) for r in rows),
              peak_ms=max(r['peak_ms'] for r in rows)))
