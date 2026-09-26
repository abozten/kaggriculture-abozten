#!/usr/bin/env python3
"""Own-world gauntlet: gauntlet_fast jobs where each seed replays a recorded DSM game's world.

    python submissions/submission_59/tools/ow.py JOBS.json OUT.jsonl [workers=11]

Patch: the day's shop draw is forced to the recorded game's shop sequence (seed -> shops from
scratch/dsm_bc/tapes), and weeds draw from their own per-(day, farm) stream (rg.py CRN), so the
shop sequence no longer depends on either farm's empty-tile count. Seeds not in the tape set
fall back to plain CRN shops. Resumable.
"""
import glob, gzip, json, os, random, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
SHOPS = {}
SHOP_K = int(os.environ.get('SHOP_K', '99'))   # pin only the first SHOP_K recorded shops
DECOY = []


def load_shops():
    p = os.path.join(ROOT, 'scratch', 'dsm_bc', 'seed_shops.json')
    if not os.path.exists(p):
        d = {}
        for f in glob.glob(os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes', '*.json.gz')):
            t = json.load(gzip.open(f, 'rt', encoding='utf-8'))
            d[str(t['seed'])] = t['shops']
        json.dump(d, open(p, 'w'))
    return {int(k): v for k, v in json.load(open(p)).items()}


def patch():
    import rg
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    rg.crn_patch()
    if getattr(K, '_s59_ow', False):
        return
    SHOPS.update(load_shops())
    if os.environ.get('DECOY'):
        DECOY.extend(x['seed'] for x in json.load(open(os.environ['DECOY'], encoding='utf-8')))
    orig = K._end_of_day

    def eod(state, env, day):
        town = state[0].observation.town
        n = len(town['unlocked_shops'])
        orig(state, env, day)
        seed = env.info.get('seed', 0)
        seq = SHOPS.get(seed)
        if seq is not None and len(town['unlocked_shops']) > n and n < len(seq):
            if n < SHOP_K:
                town['unlocked_shops'][n] = seq[n]
            elif DECOY:   # past the pinned prefix: another recorded world's shop at this slot
                d = DECOY[(DECOY.index(seed) + 1) % len(DECOY)] if seed in DECOY else None
                if d is not None and n < len(SHOPS[d]):
                    town['unlocked_shops'][n] = SHOPS[d][n]
    K._end_of_day = eod
    K._s59_ow = True


def play(job):
    import gauntlet_fast
    return gauntlet_fast.play(tuple(job))


if __name__ == '__main__':
    jobs, out = json.load(open(sys.argv[1])), sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    done = set()
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'm' in r:
                done.add((r['a'], r['b'], r['seed']))
    todo = [j for j in jobs if tuple(j) not in done]
    print('jobs', len(jobs), 'todo', len(todo), flush=True)
    with ProcessPoolExecutor(workers, initializer=patch) as ex, open(out, 'a', encoding='utf-8') as fo:
        for i, r in enumerate(ex.map(play, todo), 1):
            r['ow'] = 1
            fo.write(json.dumps(r) + '\n'); fo.flush()
            if i % 20 == 0:
                print(i, flush=True)
