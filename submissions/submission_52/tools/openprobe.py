"""Opening probe: farm.py on a replay's plan/world; each day at hour 23 prints units, money, melon
tiles (age:yield:watered), animals (kind fed cared bank), and the replay team's same view.

    python submissions/submission_52/tools/openprobe.py REPLAY TEAM [last_day=11]
"""
import contextlib, importlib, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_52/src'); sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52')
sys.stdout.reconfigure(encoding='utf-8')
import refplan
from tapeplan import plan_from_steps
from gauntlet52 import gauntlet as G
G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
from kaggle_environments import make
import kaggle_environments.envs.kaggriculture.kaggriculture as K

path, team = sys.argv[1], sys.argv[2]
LAST = int(sys.argv[3]) if len(sys.argv) > 3 else 11
r = json.load(open(path, encoding='utf-8'))
k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
st = r['steps']


def view(f, d):
    mel, ani, other = [], [], {}
    for y, row in enumerate(f['tiles']):
        for x, t in enumerate(row):
            if isinstance(t, dict) and t.get('kind') == 'PLANT' and t['crop'] == 'MELON':
                mel.append(f"{d - t['planted_day']}:{t['yield_units']}{'w' if t['watered_today'] else '-'}")
            elif isinstance(t, dict) and t.get('animal'):
                ani.append(f"{t['animal'][:2]}{'F' if t['fed_today'] else '-'}{'C' if t['cared_today'] else '-'}{t.get('pending_care_bonus', 0)}")
            elif isinstance(t, dict) and t.get('kind') == 'PLANT':
                other[t['crop'][:2]] = other.get(t['crop'][:2], 0) + 1
            elif t is None:
                other['empty'] = other.get('empty', 0) + 1
            elif isinstance(t, dict) and t.get('kind') == 'WEED':
                other['weed'] = other.get('weed', 0) + 1
            elif isinstance(t, dict) and t.get('kind') in ('COOP', 'PASTURE'):
                other['struct'] = other.get('struct', 0) + 1
    return f"units {1 + len(f['hands'])} money {f['money']:.0f} quads {''.join(q[0] + q[1] for q in f['unlocked_quadrants'][1:])} | melons {' '.join(sorted(mel))} | {' '.join(sorted(ani))} | {other}"


refplan.force_shops(K, list(st[-1][0]['observation']['town']['unlocked_shops']))
OUT = []
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import farm; importlib.reload(farm)
    farm.PLAN = plan_from_steps(refplan._ns(st), seat=k)

    def A(obs, cfg=None):
        a = farm.agent(obs, cfg)
        if obs['player'] == 0 and obs['hour'] == 23 and obs['day'] <= LAST:
            OUT.append((obs['day'], view(obs['farms'][0], obs['day'])))
        return a
    G._CACHE.clear()
    env = make('kaggriculture', configuration={'seed': r['info']['seed'], 'episodeSteps': 720}, debug=False)
    env.run([A, G._agent('cha22')])
print('plan events days 0..', LAST, [e for e in farm.PLAN['events'] if e['day'] <= LAST])
for d, v in OUT:
    print(f'd{d:2d} ref   ', view(st[d * 24 + 23][0]['observation']['farms'][k], d))
    print(f'    sub52 ', v)
