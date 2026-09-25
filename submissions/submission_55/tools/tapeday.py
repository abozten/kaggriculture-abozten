"""When does our tape hire and harvest? Play A vs B on SEED (official env), print per-day hire steps and harvest hours by product.
    python tools/tapeday.py A B SEED"""
import sys, os, json, collections, contextlib, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'submission_53', 'tools'))
import gauntlet
from kaggle_environments import make
a, b, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
    env.run([gauntlet._agent(a), gauntlet._agent(b)])
st = env.steps
for seat in (0,):
    print('seat', seat, st[0][seat]['observation'].get('player'), 'money', st[-1][0]['observation']['farms'][seat]['money'])
    for d in range(0, 30):
        hires = []; harv = collections.defaultdict(list); nunits = 0; idle = 0
        for t in range(d * 24, min(719, d * 24 + 24)):
            o = st[t][seat]['observation']; act = st[t + 1][seat]['action'] or {}
            f = o['farms'][seat]
            for m in act.get('market') or []:
                if m and m[0] == 'HIRE': hires.append(t % 24)
            units = [f['farmer']] + f['hands']
            cmds = [act.get('farmer')] + (act.get('hands') or [])
            nunits = max(nunits, len(units))
            for u, c in zip(units, cmds):
                if not c: continue
                if c[0] == 'PASS': idle += 1
                if c[0] == 'HARVEST':
                    tile = f['tiles'][u[1]][u[0]]
                    what = tile.get('crop') or tile.get('animal') if isinstance(tile, dict) else '?'
                    harv[what].append(t % 24)
        print('d%02d units %2d hires@%s idle %3d  harvest hours: %s' % (d, nunits, hires[:3] + (['..%d' % len(hires)] if len(hires) > 3 else []), idle,
              '  '.join('%s:%s' % (k[:5], ','.join(map(str, sorted(set(v))))) for k, v in harv.items())))
