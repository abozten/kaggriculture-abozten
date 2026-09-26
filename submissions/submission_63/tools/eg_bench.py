#!/usr/bin/env python3
"""Live paired bench for end-game options (CRN shops/weeds, both seats, every world).

    python submissions/submission_63/tools/eg_bench.py run OUT.jsonl VARIANTS OPPS SEED0 NSEEDS [workers]
    python submissions/submission_63/tools/eg_bench.py ladder OUT.jsonl VARIANTS [workers]   # real ladder worlds
    python submissions/submission_63/tools/eg_bench.py report OUT.jsonl

Variants are names under submission_63/build ('base' = sub 62 dist). The report gives each option's
paired delta vs base and the per-world oracle (best option in each world): the ceiling for any
day-18 option chooser, however it is learned.
"""
import collections, json, os, statistics as S, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
sys.path.insert(0, ROOT)
OURS = set(os.listdir(os.path.join(HERE, 'build')))


def init(crn=True):
    import rg, gauntlet
    if crn:
        rg.crn_patch()
    for d in OURS:
        gauntlet.AGENTS[d] = 'submissions/submission_63/build/%s/main.py' % d


def play(job):
    import gauntlet_fast
    return gauntlet_fast.play(tuple(job))


def ladder_jobs(variants):
    """sub 58's ladder bench: the 63 real ladder worlds with identified opponents (no CRN)."""
    pairs = sorted({(r['a'], r['seed']) for r in map(json.loads, open(os.path.join(ROOT, 'submissions', 'submission_58', 'runs', 'lb.jsonl')))
                    if r['b'] == 'xbase58'})
    return [(v, o, s) for v in variants for o, s in pairs]


def run(out, variants, opps, s0, n, workers, jobs=None, crn=True):
    seeds = range(s0, s0 + n)
    # Worlds are seat-symmetric (a seat swap mirrors the money exactly), so one seat suffices.
    jobs = jobs or [(v, o, s) for v in variants for o in opps for s in seeds]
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
    with ProcessPoolExecutor(workers, initializer=init, initargs=(crn,)) as ex, open(out, 'a', buffering=1) as fo:
        futs = [ex.submit(play, j) for j in jobs]
        for k, fu in enumerate(as_completed(futs), 1):
            r = fu.result(); r['crn'] = 1
            fo.write(json.dumps(r) + '\n')
            el = time.time() - t0
            log.write('%s %d/%d rate %.1f/min eta %.1fmin %s v %s %s\n' % (
                time.ctime(), k, len(jobs), k / el * 60, (len(jobs) - k) / (k / el) / 60, r['a'], r['b'],
                r.get('m', r.get('error', '')[-150:])))
    log.write('%s done\n' % time.ctime())


def load(path):
    W = collections.defaultdict(dict)
    err = 0
    for l in open(path):
        r = json.loads(l)
        if 'm' not in r or r.get('status', ['DONE', 'DONE']) != ['DONE', 'DONE']:
            err += 1; continue
        ours = 0 if r['a'] in OURS else 1
        v, o = (r['a'], r['b']) if ours == 0 else (r['b'], r['a'])
        W[(r['seed'], o, ours)][v] = r['m'][ours] - r['m'][1 - ours]
    return W, err


def report(path):
    W, err = load(path)
    W = {w: x for w, x in W.items() if 'base' in x}
    variants = sorted({v for x in W.values() for v in x} - {'base'})
    full = {w: x for w, x in W.items() if all(v in x for v in variants)}
    print('worlds %d (complete %d), errors %d' % (len(W), len(full), err))
    b = [x['base'] for x in full.values()]
    print('base: wins %d/%d  margin %+.0f' % (sum(m > 0 for m in b), len(b), S.mean(b)))
    for v in variants:
        d = [x[v] - x['base'] for x in full.values()]
        se = S.stdev(d) / len(d) ** .5
        print('%-5s d margin %+6.0f ± %4.0f  changed %3d  flips +%d/-%d' % (
            v, S.mean(d), se, sum(z != 0 for z in d),
            sum(x[v] > 0 >= x['base'] for x in full.values()), sum(x['base'] > 0 >= x[v] for x in full.values())))
    best = [max(x.values()) - x['base'] for x in full.values()]
    print('oracle (best option per world): %+.0f ± %.0f  flips +%d' % (
        S.mean(best), S.stdev(best) / len(best) ** .5, sum(max(x.values()) > 0 >= x['base'] for x in full.values())))
    close = [x for x in full.values() if abs(x['base']) < 3000]
    if close:
        print('close games (|base| < $3k): %d, oracle flips +%d, base wins %d' % (
            len(close), sum(max(x.values()) > 0 >= x['base'] for x in close), sum(x['base'] > 0 for x in close)))
    by = collections.defaultdict(list)
    for w, x in full.items():
        by[w[1]].append(x)
    for o, xs in sorted(by.items()):
        print('  %-11s n=%3d base %+6.0f  ' % (o, len(xs), S.mean(x['base'] for x in xs)) +
              '  '.join('%s %+.0f' % (v, S.mean(x[v] - x['base'] for x in xs)) for v in variants))


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        run(sys.argv[2], sys.argv[3].split(','), sys.argv[4].split(','), int(sys.argv[5]), int(sys.argv[6]),
            int(sys.argv[7]) if len(sys.argv) > 7 else 8)
    elif sys.argv[1] == 'ladder':
        v = sys.argv[3].split(',')
        run(sys.argv[2], v, None, 0, 0, int(sys.argv[4]) if len(sys.argv) > 4 else 8, jobs=ladder_jobs(v), crn=False)
    else:
        report(sys.argv[2])
