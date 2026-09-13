"""Bake a C++-trained policy table into a single-file Python agent.

    python rl/build_policy_agent.py rl/policy_cpp.txt kaggle_logs/_rlpol/main.py
"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src, dst = sys.argv[1], sys.argv[2]
quiet = '--quiet-override' in sys.argv
template = sys.argv[sys.argv.index('--template') + 1] if '--template' in sys.argv else os.path.join(ROOT, 'rl', 'agent_policy_template.py')
rows = open(src).read().split("\n")
nl, nphase, nprod, nact = map(int, rows[0].split())
hopts = list(map(int, rows[1].split()))
best = []
for r in rows[2:2 + nl * nphase * nprod]:
    lg = list(map(float, r.split()))
    best.append(max(range(nact), key=lambda i: lg[i]))
s = open(template, encoding="utf-8").read()
for k, v in dict(KG_REACT=1, KG_BLOCK=720, KG_WHEAT=1, KG_STOP=708, KG_H=8, KG_QUIET=2).items():
    s, n = re.subn(r"_kgos\.environ\.get\('%s','[^']*'\)" % k, "'%s'" % v, s); assert n == 1, k
s = s.replace("_KG_PTABLE=None  #", "_KG_PTABLE={'hopts':%r,'best':%r,'quiet_override':%r}  #" % (hopts, best, quiet), 1)
os.makedirs(os.path.dirname(dst), exist_ok=True)
open(dst, "w", encoding="utf-8", newline="\n").write(s)
print("baked %d states -> %s" % (len(best), dst))
