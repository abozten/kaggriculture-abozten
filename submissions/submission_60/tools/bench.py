#!/usr/bin/env python3
"""Pinned-rival bench over many replays (resumable, flushed progress).

    python tools/bench.py WORLDS.json OUT.jsonl VAR,VAR,... [workers=10]

WORLDS: [[replay_path, us_seat], ...]. Row key: (world, variant), world = "basename:us".
"""
import json, os, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def job(a):
    import pinned
    path, us, vs = a
    out = []
    for v in vs:
        try:
            r = pinned.run(path, us, v)
        except Exception:
            r = dict(variant=v, error=traceback.format_exc()[-600:])
        r['world'] = '%s:%d' % (os.path.basename(path), us)
        out.append(r)
    return out


if __name__ == '__main__':
    W, out, vs = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3].split(',')
    nw = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    done = set()
    if os.path.exists(out):
        for l in open(out):
            r = json.loads(l)
            if 'margin' in r:
                done.add((r['world'], r['variant']))
    jobs = []
    for path, us in W:
        wk = '%s:%d' % (os.path.basename(path), us)
        todo = [v for v in vs if (wk, v) not in done]
        for i in range(0, len(todo), 8):
            jobs.append((path, us, todo[i:i + 8]))
    print('jobs', len(jobs), 'games', sum(len(j[2]) for j in jobs), flush=True)
    t0 = time.time(); n = 0
    with ProcessPoolExecutor(nw) as ex, open(out, 'a') as fo:
        for rows in ex.map(job, jobs, chunksize=1):
            for r in rows:
                fo.write(json.dumps(r) + '\n')
                if 'error' in r:
                    print('ERR', r['world'], r['variant'], r['error'][-300:], flush=True)
            fo.flush(); n += len(rows)
            if n % 80 < len(rows):
                print('%d games %.0fs' % (n, time.time() - t0), flush=True)
    print('done %.0fs' % (time.time() - t0), flush=True)
