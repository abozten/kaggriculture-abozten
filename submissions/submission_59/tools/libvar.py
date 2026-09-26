#!/usr/bin/env python3
"""Library variant: build lib<TAG> (lib3 subs unless SUBS env) with rte JSON, play vs sub 58 (48 CRN seeds,
both seats) and the field (cha22/herd_safe/pop_robust/v57 x 24 seeds). Prints per-opponent margins.
    python libvar.py TAG '{"feed_guard": 24, ...}' [keep=0.03]"""
import json, os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RUNS = os.path.join(os.path.dirname(HERE), 'runs')
tag, rte = sys.argv[1], sys.argv[2]
keep = sys.argv[3] if len(sys.argv) > 3 else '0.03'
name = 'lib' + tag
subs = os.environ.get('SUBS', '56541087,56527482,56518845')
subprocess.run([sys.executable, os.path.join(HERE, 'build.py'), 'lib', name, subs, rte, keep], check=True, stdout=subprocess.DEVNULL)
base = []
for b in os.environ.get('BASE', 'e13').split(','):
    base += json.load(open(os.path.join(RUNS, '%s_jobs.json' % b)))
jobs = [[name if a == 'lib3F' else a, name if b == 'lib3F' else b, s] for a, b, s in base if 'lib3F' in (a, b)]
if os.environ.get('FIELD') == '0':
    jobs = [j for j in jobs if 'xtb_ridge4' in j[:2]]
jp, out = os.path.join(RUNS, 'lv_%s_jobs.json' % tag), os.path.join(RUNS, 'lv_%s.jsonl' % tag)
json.dump(jobs, open(jp, 'w'))
if os.path.exists(out):
    os.remove(out)
subprocess.run([sys.executable, os.path.join(ROOT, 'submissions', 'submission_58', 'tools', 'rg.py'), jp, out, '11', '1'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run([sys.executable, os.path.join(HERE, 'byopp.py'), out, name])
