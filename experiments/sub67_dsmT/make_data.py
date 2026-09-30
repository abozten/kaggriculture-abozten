"""Tomato-always DSM dataset: data6 seat-games played by DSM's submissions from 2026-09-29 15:39 on
(56675988, 56681605, 56692773, 56693917), which buy tomato seed in 100% of games (~22 seeds/game, first buy day 8-9).
The parent (worker_hybrid) pools every DSM version into style 0, where tomato start averages to 'never'.
Output: submissions/submission_67/data6_dsmT (index.jsonl + npz copies).
"""
import json, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / 'submissions' / 'submission_67'
SRC, OUT = S67 / 'data6', S67 / 'data6_dsmT'
KEEP = {56675988, 56681605, 56692773, 56693917}
OUT.mkdir(exist_ok=True)
kept = []
for line in (SRC / 'index.jsonl').open(encoding='utf-8'):
    r = json.loads(line)
    if r.get('ok') and r['names'][r['seat']] == 'DSM' and r.get('sub') in KEEP:
        name = f"{r['ep']}_{r['seat']}.npz"
        if not (OUT / name).exists():
            shutil.copy2(SRC / name, OUT / name)
        kept.append(r)
with (OUT / 'index.jsonl').open('w', encoding='utf-8') as f:
    for r in kept:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print(len(kept), 'seat-games', sum(r['win'] for r in kept), 'wins')
