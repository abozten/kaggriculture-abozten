"""Our farm layout on a given day (A vs B on SEED): tile map + which unit harvests pastures and when it next drops.
python tools/layout.py A B SEED DAY"""
import sys, os, contextlib, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'submission_53', 'tools'))
import gauntlet
from kaggle_environments import make
a, b, seed, day = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
    env.run([gauntlet._agent(a), gauntlet._agent(b)])
st = env.steps; seat = 0
f = st[day * 24 + 1][seat]['observation']['farms'][seat]
AB = {'WHEAT': 'w', 'CARROT': 'c', 'TOMATO': 't', 'STRAWBERRY': 'S', 'MELON': 'M', 'COW': 'C', 'SHEEP': 'H', 'GOOSE': 'G'}
for y, row in enumerate(f['tiles']):
    line = ''
    for x, t in enumerate(row):
        if (x, y) in {(4, 4), (5, 4), (4, 5), (5, 5)} and t is None: ch = '#'
        elif t == 'LOCKED': ch = 'x'
        elif t is None: ch = '.'
        elif t.get('kind') == 'WEED': ch = '%'
        elif t.get('kind') == 'PLANT': ch = AB.get(t['crop'], '?')
        else: ch = AB.get(t.get('animal'), 'o' if t.get('kind') == 'COOP' else 'p')
        line += ch + ' '
    print(line)
print('(shed-access tiles: (4,4) (5,4) (4,5) (5,5); C cow H sheep G goose S strawberry)')
for t in range(day * 24, day * 24 + 24):
    o = st[t][seat]['observation']; act = st[t + 1][seat]['action'] or {}
    fa = o['farms'][seat]; units = [tuple(fa['farmer'])] + [tuple(h) for h in fa['hands']]
    cmds = [act.get('farmer')] + (act.get('hands') or [])
    for ui, (u, c) in enumerate(zip(units, cmds)):
        tile = fa['tiles'][u[1]][u[0]]
        if c and c[0] in ('HARVEST', 'DROP') and (c[0] == 'DROP' or (isinstance(tile, dict) and tile.get('animal') in ('COW', 'SHEEP') and tile.get('yield_units', 0) > 0)):
            print('h%02d unit %2d at %s %s %s' % (t % 24, ui, u, c[0], (tile.get('animal'), tile.get('yield_units')) if isinstance(tile, dict) else ''))
