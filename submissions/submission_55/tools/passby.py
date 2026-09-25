"""Opportunistic-drop potential: for each premium unit harvested by our tape, the first later step (same day) at which
the carrying unit stands on a shed-access tile, vs its actual DROP. Also whether that unit's command there is PASS.
python tools/passby.py A B SEED"""
import sys, os, collections, contextlib, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'submission_53', 'tools'))
import gauntlet
from kaggle_environments import make
a, b, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    env = make('kaggriculture', configuration={'seed': seed, 'episodeSteps': 720}, debug=False)
    env.run([gauntlet._agent(a), gauntlet._agent(b)])
st = env.steps; seat = 0
SHED = {(4, 4), (5, 4), (4, 5), (5, 5)}
PREM = ('STRAWBERRY', 'MILK', 'WOOL', 'EGG')
gain_any, gain_pass, units_tot = collections.Counter(), collections.Counter(), collections.Counter()
for d in range(11, 30):
    carry = {}   # unit -> list of (t0, item, q)
    for t in range(d * 24, min(719, d * 24 + 24)):
        o = st[t][seat]['observation']; act = st[t + 1][seat]['action'] or {}
        f = o['farms'][seat]; units = [tuple(f['farmer'])] + [tuple(h) for h in f['hands']]
        cmds = [act.get('farmer')] + (act.get('hands') or [])
        for ui, (u, c) in enumerate(zip(units, cmds)):
            if not c: continue
            if ui in carry and u in SHED:
                for rec in carry[ui]:
                    if 'first' not in rec: rec['first'] = t; rec['pass'] = c[0] == 'PASS'
                    if rec.get('first_pass') is None and c[0] == 'PASS': rec['first_pass'] = t
            if c[0] in ('DROP', 'PLACE') and ui in carry:
                for rec in carry.pop(ui):
                    units_tot[rec['w']] += rec['q']
                    if rec.get('first') is not None and rec['first'] < t: gain_any[rec['w']] += rec['q'] * (t - rec['first'])
                    if rec.get('first_pass') is not None and rec['first_pass'] < t: gain_pass[rec['w']] += rec['q'] * (t - rec['first_pass'])
            tile = f['tiles'][u[1]][u[0]]
            if c[0] == 'HARVEST' and isinstance(tile, dict) and tile.get('yield_units', 0) > 0:
                w = tile.get('crop') or {'COW': 'MILK', 'SHEEP': 'WOOL', 'GOOSE': 'EGG'}.get(tile.get('animal'))
                if w in PREM: carry.setdefault(ui, []).append(dict(t0=t, w=w, q=tile['yield_units']))
    for ui, lst in carry.items():
        for rec in lst:
            end = d * 24 + 24; units_tot[rec['w']] += rec['q']
            if rec.get('first') is not None: gain_any[rec['w']] += rec['q'] * (end - rec['first'])
            if rec.get('first_pass') is not None: gain_pass[rec['w']] += rec['q'] * (end - rec['first_pass'])
for w in PREM:
    n = max(1, units_tot[w])
    print('%-10s units %4d  steps earlier per unit: drop-when-on-shed-tile %.1f, only-when-PASS %.1f' % (w, units_tot[w], gain_any[w] / n, gain_pass[w] / n))
