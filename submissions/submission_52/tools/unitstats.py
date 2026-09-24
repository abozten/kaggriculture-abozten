"""How is the crew organised? Per unit-day (days 11-27): ops, moves, shed visits, quadrants touched,
distinct tiles worked, ops per tile, first/last acting turn; DSM's replay seat vs farm.py on the same
plan and world (refplan setup).

    python submissions/submission_52/tools/unitstats.py REPLAY TEAM [rival=cha22]
"""
import collections, contextlib, importlib, io, json, os, statistics as S, sys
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

MOVES = {'NORTH', 'SOUTH', 'EAST', 'WEST'}
SHED = {(4, 4), (5, 4), (4, 5), (5, 5)}


def quad(p):
    return ('N' if p[1] < 5 else 'S') + ('W' if p[0] < 5 else 'E')


def stats(st, seat):
    rows = []
    kinds = collections.Counter()
    for d in range(11, 28):
        per = collections.defaultdict(lambda: dict(ops=0, moves=0, pas=0, shed=0, quads=set(), tiles=set(), opk=collections.Counter()))
        for i in range(d * 24, d * 24 + 24):
            f = st[i][0]['observation']['farms'][seat]
            act = st[i + 1][seat].get('action') or {}
            pos = [tuple(f['farmer'])] + [tuple(p) for p in f['hands']]
            units = [act.get('farmer') or ['PASS']] + list(act.get('hands') or [])
            for u, p in enumerate(pos):
                a = units[u] if u < len(units) and units[u] else ['PASS']
                r = per[u]
                if a[0] in MOVES:
                    r['moves'] += 1
                elif a[0] == 'PASS':
                    r['pas'] += 1
                else:
                    r['ops'] += 1
                    r['opk'][a[0]] += 1
                    if p in SHED and a[0] in ('PICKUP', 'DROP', 'PLACE'):
                        r['shed'] += 1
                    else:
                        r['tiles'].add(p); r['quads'].add(quad(p))
        for u, r in per.items():
            rows.append(r)
            top = max(r['opk'], key=r['opk'].get) if r['opk'] else 'none'
            kinds[top] += 1
    ops = [r['ops'] for r in rows]; mv = [r['moves'] for r in rows]
    return dict(unit_days=len(rows), ops=S.mean(ops), moves=S.mean(mv), mpo=sum(mv) / max(1, sum(ops)),
                shed_ops=S.mean(r['shed'] for r in rows), quads=S.mean(len(r['quads']) for r in rows),
                tiles=S.mean(len(r['tiles']) for r in rows), ops_per_tile=sum(ops) / max(1, sum(len(r['tiles']) for r in rows)),
                one_quad_share=sum(len(r['quads']) <= 1 for r in rows) / len(rows),
                specialist=dict(kinds.most_common(6)))


path, team = sys.argv[1], sys.argv[2]
rival = sys.argv[3] if len(sys.argv) > 3 else 'cha22'
r = json.load(open(path, encoding='utf-8'))
k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
st = r['steps']
ref = stats(st, k)
refplan.force_shops(K, list(st[-1][0]['observation']['town']['unlocked_shops']))
import farm; importlib.reload(farm)
farm.PLAN = plan_from_steps(refplan._ns(st), seat=k)
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    G._CACHE.clear()
    env = make('kaggriculture', configuration={'seed': r['info']['seed'], 'episodeSteps': 720}, debug=False)
    env.run([farm.agent, G._agent(rival)])
ours = stats(json.loads(json.dumps(env.toJSON()))['steps'], 0)
for key in ref:
    print(f'{key:16s} {team}: {ref[key]!s:60s} sub52: {ours[key]!s}' if not isinstance(ref[key], float) else f'{key:16s} {team}: {ref[key]:8.2f}   sub52: {ours[key]:8.2f}')
F = farm._FARMS.get(0)
W = collections.Counter()
for d in range(11, 28):
    W.update(F.log.get('why', [{}] * 30)[d])
print('sub52 unit-turn reasons days 11-27 (M: move, O: op), per day:', {k: round(v / 17, 1) for k, v in W.most_common()})
print('sub52 ops by kind per day:', {k: round(sum(F.log['by_op'][d].get(k, 0) for d in range(11, 28)) / 17, 1) for k in sorted({k for d in range(11, 28) for k in F.log['by_op'][d]})})
