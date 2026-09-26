#!/usr/bin/env python3
"""Live paired bench for the wool-delivery variants (CRN shops/weeds, both seats).

    python submissions/submission_62/tools/bench.py screen N SEED0          -> runs/yarn_seeds.json
    python submissions/submission_62/tools/bench.py run OUT.jsonl VARIANTS OPPS NSEEDS [workers]
    python submissions/submission_62/tools/bench.py report OUT.jsonl

Variants are 'base' (sub 58 dist) or names under submission_62/build. Opponents are gauntlet names.
Seeds come from runs/yarn_seeds.json: worlds with a YARN_STORE among the first four shops.
"""
import collections, json, os, statistics as S, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
sys.path.insert(0, ROOT)


def register():
    import gauntlet
    gauntlet.AGENTS['base'] = 'submissions/submission_58/dist/main.py'
    for d in os.listdir(os.path.join(HERE, 'build')):
        gauntlet.AGENTS[d] = 'submissions/submission_62/build/%s/main.py' % d


def init():
    import rg
    rg.crn_patch()
    register()


def shops_of(seed, days=13):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    state, env = fastsim.new_state(seed, 720)
    for t in range(1, 24 * days + 1):
        for s in state:
            s.action = {'farmer': ['PASS'], 'hands': [], 'market': []}
        K.interpreter(state, env); state[0].observation.step = t
    return list(state[0].observation.town['unlocked_shops'])


def play(job):
    import gauntlet_fast
    return gauntlet_fast.play(tuple(job))


def main():
    cmd = sys.argv[1]
    if cmd == 'screen':
        n, s0 = int(sys.argv[2]), int(sys.argv[3])
        init()
        import contextlib, io
        out = []
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            for seed in range(s0, s0 + n):
                sh = shops_of(seed)
                if sh[:4].count('YARN_STORE') >= 1:
                    out.append(dict(seed=seed, shops=sh))
        json.dump(out, open(os.path.join(HERE, 'runs', 'yarn_seeds.json'), 'w'))
        print('yarn worlds', len(out), 'of', n)
    elif cmd == 'run':
        out, variants, opps, n = sys.argv[2], sys.argv[3].split(','), sys.argv[4].split(','), int(sys.argv[5])
        workers = int(sys.argv[6]) if len(sys.argv) > 6 else 8
        sf = os.environ.get('BENCH_SEEDS', 'yarn_seeds.json')
        seeds = [w['seed'] for w in json.load(open(os.path.join(HERE, 'runs', sf)))][:n]
        jobs = [(v, o, s) for v in variants for o in opps for s in seeds] + [(o, v, s) for v in variants for o in opps for s in seeds]
        done = set()
        if os.path.exists(out):
            for l in open(out):
                r = json.loads(l)
                if 'm' in r:
                    done.add((r['a'], r['b'], r['seed']))
        jobs = [j for j in jobs if j not in done]
        log = open(out.replace('.jsonl', '.log'), 'a', buffering=1)
        log.write('%s start %d jobs (%d done)\n' % (time.ctime(), len(jobs), len(done)))
        t0 = time.time()
        with ProcessPoolExecutor(workers, initializer=init) as ex, open(out, 'a', buffering=1) as fo:
            futs = [ex.submit(play, j) for j in jobs]
            for k, fu in enumerate(as_completed(futs), 1):
                r = fu.result(); r['crn'] = 1
                fo.write(json.dumps(r) + '\n')
                el = time.time() - t0
                log.write('%s %d/%d rate %.1f/min eta %.1fmin %s v %s %s\n' % (time.ctime(), k, len(jobs), k / el * 60, (len(jobs) - k) / (k / el) / 60, r['a'], r['b'], r.get('m', r.get('error', '')[-150:])))
        log.write('%s done\n' % time.ctime())
    elif cmd == 'report':
        report(sys.argv[2])


def report(path):
    W = collections.defaultdict(dict)
    err = 0
    for l in open(path):
        r = json.loads(l)
        if 'm' not in r:
            err += 1; continue
        ours = 0 if r['b'] in OPPS_SEEN or not r['a'] in OPPS_SEEN else 1
        v, o = (r['a'], r['b']) if ours == 0 else (r['b'], r['a'])
        W[(r['seed'], o, ours)][v] = r['m'][ours] - r['m'][1 - ours]
    variants = sorted({v for x in W.values() for v in x})
    print('worlds', len(W), 'errors', err)
    base = {w: x['base'] for w, x in W.items() if 'base' in x}
    print('base: wins %d/%d  margin %.0f' % (sum(m > 0 for m in base.values()), len(base), S.mean(base.values())))
    for v in variants:
        if v == 'base':
            continue
        ws = [w for w in W if v in W[w] and 'base' in W[w]]
        d = [W[w][v] - W[w]['base'] for w in ws]
        if not d:
            continue
        se = S.stdev(d) / len(d) ** .5 if len(d) > 1 else 0
        print('%-6s n=%3d  d margin %+6.0f ± %4.0f  wins %3d vs base %3d  changed %d  flips +%d/-%d' % (
            v, len(d), S.mean(d), se, sum(W[w][v] > 0 for w in ws), sum(W[w]['base'] > 0 for w in ws), sum(x != 0 for x in d),
            sum(W[w][v] > 0 >= W[w]['base'] for w in ws), sum(W[w]['base'] > 0 >= W[w][v] for w in ws)))
        by = collections.defaultdict(list)
        for w in ws:
            by[w[1]].append(W[w][v] - W[w]['base'])
        print('        by opp: ' + '  '.join('%s %+.0f (%d)' % (o, S.mean(x), sum(y != 0 for y in x)) for o, x in sorted(by.items())))


OPPS_SEEN = {'ts', 'cha22', 'evgen', 'master_v3', 'herd_safe', 'herd_safe_v3', 'pop_robust', 'v57', 'v54', 'pipe16', 'hybrid59', 'sub50', 'sub53', 'hs', 'v9_4', 'fsv2', 'shepherds', 'wonderful', 'harvest_ledger'}

if __name__ == '__main__':
    main()
