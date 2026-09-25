"""Build the plan library (src/plans.json) from top-team replays: one entry per (episode, seat) of the
listed teams - the plan it executed (tapeplan), its full shop sequence, final money and opponent.

    python submissions/submission_52/tools/buildlib.py REPLAY_DIR TEAM[,TEAM...] [out=src/plans.json]
"""
import glob, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52')
import refplan
from tapeplan import plan_from_steps

d, teams = sys.argv[1], sys.argv[2].split(',')
out = sys.argv[3] if len(sys.argv) > 3 else 'submissions/submission_52/src/plans.json'
lib = []
for p in sorted(glob.glob(os.path.join(d, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']
    for k, n in enumerate(names):
        team = next((t for t in teams if t in n), None)
        if team is None:
            continue
        st = r['steps']
        plan = plan_from_steps(refplan._ns(st), seat=k)
        f = st[-1][0]['observation']['farms']
        lib.append(dict(ep=os.path.basename(p), team=team, shops=list(st[-1][0]['observation']['town']['unlocked_shops']),
                        money=f[k]['money'], opp=f[1 - k]['money'], events=sorted(plan['events'], key=lambda e: e['day']),
                        filler=plan['filler']))
json.dump(lib, open(out, 'w', encoding='utf-8'))
print(len(lib), 'plans ->', out, {t: sum(e['team'] == t for e in lib) for t in teams})
