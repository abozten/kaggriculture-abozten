#!/usr/bin/env python3
"""Executor variant on the foresight tapes: build pd<TAG>_<ep> with rte settings, then play it in DSM's
seat of each recorded world vs OPPS. Prints margin/wins per opponent (and base pd if present in p2).
    python pdvar.py TAG '{"feed_guard": 24}' [OPPS=pop_robust,cha22,xtb_ridge4] [N=100]"""
import json, os, sys, subprocess, collections, statistics as S
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa
RUNS = os.path.join(build.SUB, 'runs')


def job(a):
    tag, rte, x = a
    import contextlib, io
    name = 'pd%s_%d' % (tag, x['ep'])
    if not os.path.exists(os.path.join(build.SUB, 'build', name, 'main.py')):
        with contextlib.redirect_stdout(io.StringIO()):
            build.build_rte(name, [x['ep']], rte=rte, seat=x['dsm_seat'])
    return name


def agg(path, tag):
    pick = {x['seed']: x for x in json.load(open(os.path.join(RUNS, os.environ.get('PICK', 'px_pick.json')), encoding='utf-8'))}
    res = collections.defaultdict(list)
    for l in open(path):
        r = json.loads(l)
        if 'm' not in r:
            continue
        x = pick[r['seed']]; cs = x['dsm_seat']; names = [r['a'], r['b']]
        c = names[cs].split('_')[0]
        res[(c, names[1 - cs])].append(r['m'][cs] - r['m'][1 - cs])
    for k, v in sorted(res.items()):
        print('%-10s vs %-12s n=%3d margin %+6.1fk ± %.1fk wins %d' % (k[0], k[1], len(v), S.mean(v) / 1e3, S.stdev(v) / len(v) ** .5 / 1e3, sum(m > 0 for m in v)), flush=True)


if __name__ == '__main__':
    tag, rte = sys.argv[1], json.loads(sys.argv[2])
    opps = sys.argv[3].split(',') if len(sys.argv) > 3 else ['pop_robust', 'cha22', 'xtb_ridge4']
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    sel = json.load(open(os.path.join(RUNS, os.environ.get('PICK', 'px_pick.json')), encoding='utf-8'))[:n]
    with Pool(10) as p:
        p.map(job, [(tag, rte, x) for x in sel])
    jobs = []
    for x in sel:
        for o in opps:
            j = [None, None, x['seed']]; j[x['dsm_seat']] = 'pd%s_%d' % (tag, x['ep']); j[x['opp_seat']] = o; jobs.append(j)
    jp = os.path.join(RUNS, 'pv_%s_jobs.json' % tag); out = os.path.join(RUNS, 'pv_%s.jsonl' % tag)
    json.dump(jobs, open(jp, 'w'))
    if os.path.exists(out) and os.environ.get('KEEP') != '1':
        os.remove(out)
    subprocess.run([sys.executable, os.path.join(HERE, 'ow.py'), jp, out, '11'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    agg(out, tag)
