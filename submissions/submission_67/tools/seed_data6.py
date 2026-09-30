"""Seed data6 with data5's games, with the grid taken from data4.

data5's team games were dumped before the cpp_bridge `cls` fix (2026-09-30), so every coop or pasture with an animal
reads as empty in grid channels 0 and 12. data4's Python dump has the right grid. Everything else about data5 is kept:
its glob (style numbering of top_subs.json), relabeled ulab and index rows. Asserts that the two dumps agree
everywhere except those grid cells and the glob style block. Games missing from data4 are left for dump_cpp.py
(fixed DLL), which skips every npz written here.

Usage: python submissions/submission_67/tools/seed_data6.py [procs=8]
Then:  S67_DATA=data6 S67_TEAMS=1 S67_NSTYLE=32 S67_RELABEL=1 python submissions/submission_67/tools/dump_cpp.py
       S67_DATA=data6 python submissions/submission_67/tools/repair_cpp_labels.py
"""
import json
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import shutil
import sys

import numpy as np

S67 = Path(__file__).resolve().parents[1]
D4, D5, D6 = S67 / 'data4', S67 / 'data5', S67 / 'data6'
sys.path.insert(0, str(S67 / 'src'))
os.environ.setdefault('S67_NSTYLE', '32')
import feat as F  # noqa: E402

STYLE = slice(F.NG0 - F.N_STYLE, F.NG0)


def one(name):
    out = D6 / name
    if out.exists():
        return 'skip'
    a, b = np.load(D4 / name), np.load(D5 / name)
    for k in ('ut', 'units', 'mlab'):
        assert (a[k] == b[k]).all(), (name, k)
    diff = a['glob'] != b['glob']
    diff[:, STYLE] = False
    assert not diff.any(), (name, 'glob outside the style block')
    g = a['grid'] != b['grid']
    assert not g[:, [c for c in range(F.NCH) if c not in (0, 12)]].any(), (name, 'grid outside cls / ocls')
    tmp = out.with_suffix('.tmp.npz')
    np.savez_compressed(tmp, grid=a['grid'], glob=b['glob'], mlab=b['mlab'], ut=b['ut'], units=b['units'],
                        ulab=b['ulab'])
    os.replace(tmp, out)
    return 'fixed' if g.any() else 'same'


def main():
    procs = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    D6.mkdir(exist_ok=True)
    rows = [json.loads(line) for line in (D5 / 'index.jsonl').open(encoding='utf-8')]
    keep = [r for r in rows if r['ok'] and (D4 / f"{r['ep']}_{r['seat']}.npz").exists()]
    names = [f"{r['ep']}_{r['seat']}.npz" for r in keep]
    with ProcessPoolExecutor(procs) as ex:
        res = list(ex.map(one, names, chunksize=16))
    index = D6 / 'index.jsonl'
    have = set()
    if index.exists():
        have = {(r['ep'], r['seat']) for r in map(json.loads, index.open(encoding='utf-8'))}
    with index.open('a', encoding='utf-8') as f:
        for r in keep:
            if (r['ep'], r['seat']) not in have:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    shutil.copyfile(D5 / 'styles.json', D6 / 'styles.json')
    print({k: res.count(k) for k in set(res)}, 'seeded', len(keep), 'of', len(rows), 'left for dump_cpp',
          len(rows) - len(keep), flush=True)


if __name__ == '__main__':
    main()
