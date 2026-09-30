"""Latest-agents subset of data6 for the worker_hybrid Colab trainer (experiments/sub67_entitybc notebook).

Keeps seat-games played on or after CUTOFF (every team's current generation; older submissions lose almost all
their games). DSM's current games (team slot 4) move to slot 0, the slot worker_hybrid plays: the old DSM tapes
in slot 0 all predate the cutoff. The npz glob one-hot is rewritten to match.

Output: submissions/submission_67/data6_latest/ and data6_latest.zip (data6_latest/*, plus opponents/*.py and
init/worker_hybrid.pt for the fine-tune arm). Upload the zip to MyDrive/kagg_s67/.
Usage: python experiments/sub67_latestbc/make_latest.py [--cutoff "2026-09-28 00:00"]
Run sub_table.py first (writes data6/seat_subs.json).
"""
import argparse
import collections
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / 'submissions' / 'submission_67'
SRC, OUT = S67 / 'data6', S67 / 'data6_latest'
os.environ.setdefault('S67_NSTYLE', '32')
sys.path.insert(0, str(S67 / 'src'))
import feat as F  # noqa: E402

SO = F.NG0 - F.N_STYLE
RESTYLE = {4: 0}   # current DSM -> the DSM slot
OPPONENTS = {'whyb': S67 / 'build' / 'whyb' / 'main.py', 'vit2': S67 / 'build' / 'vit2' / 'main.py'}
INIT = ROOT / 'experiments' / 'sub67_entitybc' / 'worker_tokens' / '1bd911a1879498de' / 'worker_hybrid.pt'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cutoff', default='2026-09-28 00:00')
    a = ap.parse_args()
    rows = [json.loads(line) for line in (SRC / 'index.jsonl').open(encoding='utf-8')]
    subs = json.loads((SRC / 'seat_subs.json').read_text())
    missing = [r for r in rows if f"{r['ep']}_{r['seat']}" not in subs]
    assert not missing, f'{len(missing)} rows lack seat_subs; rerun sub_table.py'
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    kept = []
    for r in rows:
        sub, t = subs[f"{r['ep']}_{r['seat']}"]
        if not r['ok'] or not t or t < a.cutoff:
            continue
        name = f"{r['ep']}_{r['seat']}.npz"
        style = RESTYLE.get(r['style'], r['style'])
        if style != r['style']:
            z = dict(np.load(SRC / name))
            z['glob'][:, SO:SO + F.N_STYLE] = 0
            z['glob'][:, SO + style] = 1
            np.savez_compressed(OUT / name, **z)
        else:
            shutil.copyfile(SRC / name, OUT / name)
        kept.append(dict(r, style=style, data6_style=r['style'], team_sub=sub, t=t))
    with (OUT / 'index.jsonl').open('w', encoding='utf-8') as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    shutil.copyfile(SRC / 'styles.json', OUT / 'styles.json')
    (OUT / 'latest.json').write_text(json.dumps(dict(cutoff=a.cutoff, restyle=RESTYLE, source='data6',
                                                     rows=len(kept)), indent=1))
    c = collections.Counter((r['style'], r['names'][r['seat']]) for r in kept)
    for k, v in sorted(c.items()):
        print(k[0], k[1].encode('ascii', 'replace').decode(), v)
    cal = sum(r['ep'] % 40 == 0 and r['style'] == 0 for r in kept)
    val = sum(r['ep'] % 40 == 20 and r['style'] == 0 for r in kept)
    print('kept', len(kept), 'of', len(rows), 'turns', sum(r['turns'] for r in kept), 'DSM cal/val games', cal, val)
    zpath = S67 / 'data6_latest.zip'
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_STORED) as z:     # npz are already compressed
        for p in sorted(OUT.iterdir()):
            z.write(p, 'data6_latest/' + p.name)
        for n, p in OPPONENTS.items():
            z.write(p, f'opponents/{n}_main.py')
        z.write(INIT, 'init/worker_hybrid.pt')
    print('wrote', zpath, round(zpath.stat().st_size / 2**20), 'MB')


if __name__ == '__main__':
    main()
