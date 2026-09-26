#!/usr/bin/env python3
"""Precompute router packages for DSM tapes (parallel, resumable).

    python submissions/submission_59/tools/lib.py SUB[,SUB...]   -> scratch/dsm_bc/lib/<ep>_<seat>.json.gz

Package: cleaned tape (buys trimmed to recorded fills), ghost unit positions, recorded money per
step, recorded shop sequence, day-start tile-class grids (from scratch/dsm_bc/rows.jsonl), margin.
"""
import glob, gzip, json, os, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402

ROOT = build.ROOT
LIB = os.path.join(ROOT, 'scratch', 'dsm_bc', 'lib')


def job(args):
    ep, seat, grids = args
    out = os.path.join(LIB, '%d_%d.json.gz' % (ep, seat))
    if os.path.exists(out):
        return out
    tape, meta = build.dsm_tape(ep, seat)
    pos, fills, mp = build.ghost(meta, seat)
    pkg = dict(ep=ep, seat=seat, sub=meta['sub'], shops=meta['shops'], money=meta['money'][seat],
               margin=meta['money'][seat] - meta['money'][1 - seat], tape=build.clean(tape, fills), ghost=pos,
               recm=mp, grids=grids)
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        json.dump(pkg, f, separators=(',', ':'))
    return out


def main():
    subs = set(int(s) for s in sys.argv[1].split(','))
    os.makedirs(LIB, exist_ok=True)
    grids = {}
    for line in open(os.path.join(ROOT, 'scratch', 'dsm_bc', 'rows.jsonl'), encoding='utf-8'):
        g = json.loads(line)
        if g['sub'] not in subs or not g['match']:
            continue
        for r in g['rows']:
            grids.setdefault((g['ep'], r['seat']), {})[r['x']['day']] = r['grid0']
    jobs = [(ep, seat, gr) for (ep, seat), gr in grids.items()]
    print('packages', len(jobs), flush=True)
    with Pool(10) as pool:
        for i, p in enumerate(pool.imap_unordered(job, jobs), 1):
            if i % 25 == 0:
                print(i, p, flush=True)
    print('done', len(glob.glob(os.path.join(LIB, '*.json.gz'))))


if __name__ == '__main__':
    main()
