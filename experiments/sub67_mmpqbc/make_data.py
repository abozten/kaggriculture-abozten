"""Refined M & M & P & Q dataset: data5 seat-games played by MMPQ's strong late submissions only.

MMPQ's submission id per game comes from the tape (`subs`). Before 56607039 (2026-09-27) MMPQ won ~30% of its games
with a negative margin; the four later submissions win 88% at +$11k. Output: submissions/submission_67/data5_mmpq
(index.jsonl with an added `msub` field; style numbering is data5's, MMPQ = 1).

Features come from data4, labels from data5. data5's team games were re-dumped with the C++ bridge, whose `cls`
encoder (before the 2026-09-30 fix in submission_40_r/tools/cpp_bridge.cpp) wrote every coop/pasture holding an animal
as an empty structure (grid channels 0 and 12). The live agent encodes with feat.py, which shows the animal, as data4
does. units / mlab are identical between the dumps; ulab differs on ~0.5% of units (dead ops relabeled to PASS).
"""
import numpy as np
import collections
import gzip
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / 'submissions' / 'submission_67'
SRC, FEAT, OUT = S67 / 'data5', S67 / 'data4', S67 / 'data5_mmpq'
KEEP = {56607039, 56612150, 56624842, 56640167}
TAPES = [ROOT / 'scratch' / 'top_bc' / 'tapes', ROOT / 'scratch' / 'dsm_bc' / 'tapes']


def tape(ep):
    for d in TAPES:
        p = d / f'{ep}.json.gz'
        if p.exists():
            return json.load(gzip.open(p, 'rt', encoding='utf-8'))
    raise FileNotFoundError(ep)


def main():
    OUT.mkdir(exist_ok=True)
    rows = [json.loads(line) for line in (SRC / 'index.jsonl').open(encoding='utf-8')]
    kept = []
    for r in rows:
        if not r['ok'] or r['names'][r['seat']] != 'M & M & P & Q':
            continue
        sub = tape(r['ep']).get('subs', {}).get(str(r['seat']))
        if sub in KEEP:
            name = f"{r['ep']}_{r['seat']}.npz"
            f, lab = np.load(FEAT / name), np.load(SRC / name)
            assert all((f[k] == lab[k]).all() for k in ('ut', 'units', 'mlab')), name
            np.savez_compressed(OUT / name, **{k: f[k] for k in f.files if k != 'ulab'}, ulab=lab['ulab'])
            kept.append(dict(r, msub=sub))
    with (OUT / 'index.jsonl').open('w', encoding='utf-8') as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    shutil.copyfile(SRC / 'styles.json', OUT / 'styles.json')
    print(len(kept), 'seat-games', collections.Counter(r['msub'] for r in kept),
          'win %.2f' % (sum(r['win'] for r in kept) / len(kept)),
          'train/cal/val', sum(r['ep'] % 20 != 0 for r in kept), sum(r['ep'] % 40 == 0 for r in kept),
          sum(r['ep'] % 40 == 20 for r in kept))


if __name__ == '__main__':
    main()
