#!/usr/bin/env python3
"""Pinned replays of every official sub 58 game with variants in our seat (rival = its recorded actions).

    python submissions/submission_62/tools/pinned_sweep.py OUT.jsonl VARIANTS [workers]

VARIANTS: 'base' or submission_62 build names. Resumable. The rival is open loop (cannot react),
so read the result as a same-world screen, not a live duel.
"""
import glob, json, os, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_60', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clone_anatomy as C


def job(a):
    path, v = a
    import pinned
    us = json.load(open(path, encoding='utf-8'))['info']['TeamNames'].index('abozten')
    p = 'base' if v == 'base' else os.path.join(HERE, 'build', v, 'main.py')
    try:
        r = pinned.run(path, us, p)
    except Exception as e:
        return dict(ep=int(os.path.basename(path).split('-')[1]), v=v, error=repr(e)[-300:])
    r['ep'] = int(os.path.basename(path).split('-')[1]); r['v'] = v; r['variant'] = v
    return r


if __name__ == '__main__':
    out, variants = sys.argv[1], sys.argv[2].split(',')
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    fs = sorted({os.path.basename(f): f for D in C.DIRS for f in glob.glob(D + '/episode-*-replay.json')}.values())
    done = set()
    if os.path.exists(out):
        for l in open(out):
            r = json.loads(l)
            if 'margin' in r:
                done.add((r['ep'], r['v']))
    jobs = [(f, v) for v in variants for f in fs if (int(os.path.basename(f).split('-')[1]), v) not in done]
    print('jobs', len(jobs), flush=True)
    with ProcessPoolExecutor(workers) as ex, open(out, 'a') as fo:
        for k, fu in enumerate(as_completed([ex.submit(job, j) for j in jobs]), 1):
            r = fu.result(); fo.write(json.dumps(r) + '\n'); fo.flush()
            if k % 20 == 0:
                print(k, flush=True)
