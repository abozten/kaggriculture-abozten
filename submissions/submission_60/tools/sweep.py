#!/usr/bin/env python3
"""Pinned-replay sweep: python tools/sweep.py OUT.jsonl EP,EP,... VAR,VAR,... [workers=10]  (resumable)"""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def job(a):
    import contextlib, io, traceback
    import pinned
    ep, vs = a
    try:
        return pinned.world(ep, vs)
    except Exception:
        return [dict(ep=ep, error=traceback.format_exc()[-800:])]


if __name__ == '__main__':
    out, eps, vs = sys.argv[1], [int(x) for x in sys.argv[2].split(',')], sys.argv[3].split(',')
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    done = set()
    if os.path.exists(out):
        for l in open(out):
            r = json.loads(l)
            if 'margin' in r:
                done.add((r['ep'], r['variant']))
    jobs = []
    for ep in eps:
        todo = [v for v in vs if (ep, v) not in done]
        for i in range(0, len(todo), 4):          # base is replayed per chunk (cheap) for the skip log
            jobs.append((ep, todo[i:i + 4]))
    t0 = time.time()
    with ProcessPoolExecutor(w) as ex, open(out, 'a') as fo:
        for rows in ex.map(job, jobs):
            for r in rows:
                if r.get('variant') == 'base' and (r['ep'], 'base') in done:
                    continue
                done.add((r.get('ep'), r.get('variant')))
                fo.write(json.dumps(r) + '\n')
                if 'error' in r: print(r['error'], flush=True)
            fo.flush()
    print('done %.0fs' % (time.time() - t0), flush=True)
