"""Forecast accuracy of the PX rival model: python tools/fcacc.py CAND OPP[,OPP] SEED"""
import contextlib, io, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gauntlet
from kaggle_environments import make
cand, opps, seed = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3])
for opp in opps:
    gauntlet._CACHE.clear()
    a = gauntlet._agent(cand); b = gauntlet._agent(opp); G = a.__globals__
    tally = collections.defaultdict(lambda: [0, 0, 0, 0])  # sold, surprise units, alarms, alarm-turns-total
    prevpred = {}
    def wrap(obs, cfg=None):
        act = a(obs, cfg)
        st = G['_PX_STATES'][int(obs['player'])]
        step = int(obs['step'])
        for item in G['_PX_ITEMS']:
            # rival sales recorded for step-1 this turn
            sold = sum(n for s, n in st['sales'][item] if s == step - 1)
            p = prevpred.get(item)
            if p is not None and step >= 200:
                t = tally[item]
                t[0] += sold
                if p < 0.5: t[1] += sold
                elif sold == 0: t[2] += 1
                if p >= 0.5: t[3] += 1
            try:
                prevpred[item] = G['_px_rival_path'](obs, st, item, 2)[0] if step >= 96 else None
            except Exception:
                prevpred[item] = None
        return act
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        env = make("kaggriculture", configuration={"seed": seed, "episodeSteps": 720}, debug=True)
        env.run([wrap, b])
    for item, t in tally.items():
        print(f"{opp:10s} {item:11s} rival sold {t[0]:4d}  unpredicted {t[1]:4d} ({t[1]/max(1,t[0]):.0%})  alarm turns {t[3]:4d} of which empty {t[2]:4d}")
