#!/usr/bin/env python3
"""Shop-foresight depth: play pdF24_<ep> (DSM's own tape + feed guard) vs OPP in its recorded world, with
only the first K recorded shops pinned; later shops come from the next picked world (decoy).
    python depth.py K[,K...] [OPP=xtb_ridge4] [N=100]"""
import json, os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pdvar  # noqa
RUNS = pdvar.RUNS
ks = sys.argv[1].split(',')
opp = sys.argv[2] if len(sys.argv) > 2 else 'xtb_ridge4'
n = int(sys.argv[3]) if len(sys.argv) > 3 else 100
pick = os.path.join(RUNS, 'px_pick.json')
sel = json.load(open(pick, encoding='utf-8'))[:n]
jobs = []
for x in sel:
    j = [None, None, x['seed']]; j[x['dsm_seat']] = 'pdF24_%d' % x['ep']; j[x['opp_seat']] = opp; jobs.append(j)
jp = os.path.join(RUNS, 'dp_jobs_%s.json' % opp); json.dump(jobs, open(jp, 'w'))
for k in ks:
    out = os.path.join(RUNS, 'dp_%s_%s.jsonl' % (k, opp))
    env = dict(os.environ, SHOP_K=k, DECOY=pick)
    subprocess.run([sys.executable, os.path.join(HERE, 'ow.py'), jp, out, '11'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('K =', k, flush=True)
    pdvar.agg(out, 'F24')
