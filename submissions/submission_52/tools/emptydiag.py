"""Why are tiles empty? Run farm.py on a replay's plan/world (refplan setup) and classify, at every
day end, each empty or structure-only tile: reserved for a crop event / an animal event / free.

    python submissions/submission_52/tools/emptydiag.py REPLAY TEAM [rival=cha22]
"""
import collections, contextlib, importlib, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_52/src'); sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52')
import refplan
from tapeplan import plan_from_steps
from gauntlet52 import gauntlet as G
G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
from kaggle_environments import make
import kaggle_environments.envs.kaggriculture.kaggriculture as K

path, team = sys.argv[1], sys.argv[2]
rival = sys.argv[3] if len(sys.argv) > 3 else 'cha22'
r = json.load(open(path, encoding='utf-8'))
k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
st = r['steps']
refplan.force_shops(K, list(st[-1][0]['observation']['town']['unlocked_shops']))
import farm; importlib.reload(farm)
farm.PLAN = plan_from_steps(refplan._ns(st), seat=k)
rows = collections.defaultdict(collections.Counter)
base = farm.agent


def agent(obs, cfg=None):
    a = base(obs, cfg)
    if obs['hour'] == 23 and obs['player'] == 0:
        F = farm._FARMS.get(0)
        f = obs['farms'][0]
        for y, row in enumerate(f['tiles']):
            for x, t in enumerate(row):
                if t == 'LOCKED':
                    continue
                res = F.reserved.get((x, y)) if F else None
                if t is None:
                    kind = 'empty'
                elif isinstance(t, dict) and t.get('kind') in ('COOP', 'PASTURE') and not t.get('animal'):
                    kind = 'struct'
                elif isinstance(t, dict) and t.get('kind') == 'WEED':
                    kind = 'weed'
                else:
                    continue
                why = 'free' if not res else f'res_{res[0]}_{res[1][:3]}_in{res[2] - obs["day"]:+d}'
                rows[obs['day']][f'{kind}:{why if kind != "weed" else ""}'] += 1
    return a


with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    G._CACHE.clear()
    env = make('kaggriculture', configuration={'seed': r['info']['seed'], 'episodeSteps': 720}, debug=False)
    env.run([agent, G._agent(rival)])
tot = collections.Counter()
for d in sorted(rows):
    tot.update(rows[d])
    print(d, dict(rows[d]))
print('TOTAL days 6-28:', dict(sum((rows[d] for d in range(6, 29)), collections.Counter()).most_common()))
