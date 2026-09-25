#!/usr/bin/env python3
"""Route gauntlet: gauntlet_fast jobs with optional common-random-number shops.

    python submissions/submission_58/tools/rg.py JOBS.json OUT.jsonl [workers=11] [crn=1]

JOBS: [[a, b, seed], ...]. With crn=1 the engine's weed spawns draw from their own stream
(derived from the day's RNG state and the farm index), so the day's shop draw is the first
draw of the day RNG: the shop sequence depends on the seed only, not on either farm's layout.
Each shop is still uniform and each empty tile still spawns a weed with the configured chance,
so expectations are unchanged; games on one seed become paired across our variants.
Resumable: jobs already in OUT are skipped.
"""
import json, os, random, sys, time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'submission_53', 'tools'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))


def crn_patch():
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, '_s58_crn', False):
        return
    orig = K._spawn_weeds
    calls = {}

    def spawn(farm, board_size, weed_chance, rng):
        key = hash(rng.getstate())
        n = calls[key] = calls.get(key, 0) + 1
        if len(calls) > 4096:
            calls.clear(); calls[key] = n
        # the day's two calls are farm 0 then farm 1: the stream depends on (day RNG, farm) only
        return orig(farm, board_size, weed_chance, random.Random(hash((key, (n - 1) % 2))))
    K._spawn_weeds = spawn
    K._s58_crn = True


def init(crn):
    if crn:
        crn_patch()


def play(job):
    import gauntlet_fast
    return gauntlet_fast.play(tuple(job))


if __name__ == '__main__':
    jobs, out = json.load(open(sys.argv[1])), sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    crn = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    done = set()
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'm' in r:
                done.add((r['a'], r['b'], r['seed']))
    todo = [j for j in jobs if tuple(j) not in done]
    print('jobs', len(jobs), 'todo', len(todo), 'crn', crn, flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(workers, initializer=init, initargs=(crn,)) as ex, open(out, 'a', encoding='utf-8') as fo:
        for k, r in enumerate(ex.map(play, todo, chunksize=1)):
            r['crn'] = crn
            fo.write(json.dumps(r) + '\n'); fo.flush()
            if k % 50 == 0 or 'error' in r:
                print(k + 1, '/', len(todo), '%.0fs' % (time.time() - t0), r.get('a'), r.get('b'), r.get('seed'), r.get('m'), r.get('error', '')[-300:], flush=True)
    print('done', time.time() - t0, flush=True)
