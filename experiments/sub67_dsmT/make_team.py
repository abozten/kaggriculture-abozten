"""Single-team recent-version dataset from data6: python make_team.py NAME "TEAM" SUB,SUB,...  -> submissions/submission_67/data6_NAME
Same as make_data.py (dsmT) but for any team; rows are restyled to slot 0 at fine-tune time."""
import json, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / 'submissions' / 'submission_67'
name, team, subs = sys.argv[1], sys.argv[2], {int(x) for x in sys.argv[3].split(',')}
SRC, OUT = S67 / 'data6', S67 / f'data6_{name}'
OUT.mkdir(exist_ok=True)
kept = []
for line in (SRC / 'index.jsonl').open(encoding='utf-8'):
    r = json.loads(line)
    if r.get('ok') and r['names'][r['seat']] == team and r.get('sub') in subs:
        f = f"{r['ep']}_{r['seat']}.npz"
        if not (OUT / f).exists(): shutil.copy2(SRC / f, OUT / f)
        kept.append(r)
with (OUT / 'index.jsonl').open('w', encoding='utf-8') as fh:
    for r in kept: fh.write(json.dumps(r, ensure_ascii=False) + '\n')
print(name, len(kept), 'seat-games', sum(r['win'] for r in kept), 'wins')
