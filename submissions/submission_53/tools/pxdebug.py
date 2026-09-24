"""Trace PX decisions: python tools/pxdebug.py CAND OPP SEED STEP[,STEP...]"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gauntlet
from kaggle_environments import make
cand, opp, seed, steps = sys.argv[1], sys.argv[2], int(sys.argv[3]), {int(s) for s in sys.argv[4].split(',')}
a = gauntlet._agent(cand); b = gauntlet._agent(opp); G = a.__globals__
def wrap(obs, cfg=None):
    act = a(obs, cfg)
    if int(obs['step']) in steps:
        st = G['_PX_STATES'][int(obs['player'])]
        stock = G['_px_stock'](obs, act)
        print('step', obs['step'], 'room', G['_px_room'](obs, stock), 'stock', {k: v for k, v in stock.items() if v})
        for item in G['_PX_ITEMS']:
            if stock.get(item, 0) > 0:
                H = 30
                print(' ', item, 'plan', G['_px_plan'](obs, st, item, stock[item]), 'inv', obs['market']['inventory'][item] - 10000,
                      'rival', [round(x, 1) for x in G['_px_rival_path'](obs, st, item, H)], 'hours', st['hours'][item])
        print('  market', act.get('market'))
    return act
with contextlib.redirect_stderr(io.StringIO()):
    env = make("kaggriculture", configuration={"seed": seed, "episodeSteps": 720}, debug=True)
    env.run([wrap, b])
