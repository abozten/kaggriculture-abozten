"""Premium harvest load of our tape: per day, HARVEST ops on strawberry/animal tiles, distinct tiles, and the
carry delay (steps from harvest to the unit's next DROP / end of day). python tools/harvload.py A B SEED"""
import sys, os, collections, contextlib, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'submission_53', 'tools'))
import gauntlet
from kaggle_environments import make
a, b, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
    env.run([gauntlet._agent(a), gauntlet._agent(b)])
st = env.steps; seat = 0
tot_units = collections.Counter(); delay = collections.defaultdict(list)
for d in range(11, 30):
    ops = collections.Counter(); tiles = collections.defaultdict(set); pend = {}
    for t in range(d * 24, min(719, d * 24 + 24)):
        o = st[t][seat]['observation']; act = st[t + 1][seat]['action'] or {}
        f = o['farms'][seat]; units = [f['farmer']] + f['hands']
        cmds = [act.get('farmer')] + (act.get('hands') or [])
        for ui, (u, c) in enumerate(zip(units, cmds)):
            if not c: continue
            tile = f['tiles'][u[1]][u[0]]
            if c[0] == 'HARVEST' and isinstance(tile, dict) and tile.get('yield_units', 0) > 0:
                what = tile.get('crop') or {'COW': 'MILK', 'SHEEP': 'WOOL', 'GOOSE': 'EGG'}.get(tile.get('animal'))
                if what in ('STRAWBERRY', 'MILK', 'WOOL', 'EGG'):
                    ops[what] += 1; tiles[what].add(tuple(u)); tot_units[what] += tile['yield_units']
                    pend.setdefault(ui, []).append((t, what, tile['yield_units']))
            if c[0] in ('DROP', 'PLACE') and ui in pend:
                for (t0, w, q) in pend.pop(ui): delay[w].append((t - t0, q))
    for ui, lst in pend.items():
        for (t0, w, q) in lst: delay[w].append((d * 24 + 24 - t0, q))
    print('d%02d premium harvest ops %s' % (d, dict(ops)))
for w, v in delay.items():
    n = sum(q for _, q in v); print('%-10s units %4d  unit-weighted mean carry delay %.1f steps' % (w, n, sum(dl * q for dl, q in v) / max(1, n)))
