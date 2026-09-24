"""Gate status (armed step, events) in CAND's games vs OPP on the h1 holdout, worst first.
    python tools/lostgate.py H1.jsonl REC_NAME RUN_NAME OPP"""
import json, sys, os, contextlib, io
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run(job):
    seed, seat, name, opp = job
    import gauntlet_fast as GF
    a = GF._agent(name); b = GF._agent(opp)
    with contextlib.redirect_stdout(io.StringIO()):
        m, _, _ = GF.rollout([a, b] if seat == 0 else [b, a], seed)
    t = a.telemetry
    return seed, seat, m[seat] - m[1 - seat], t['dumper_step'], t['fr_n'], t['px_holds']


if __name__ == '__main__':
    f, rec, name, opp = sys.argv[1:5]
    g = {}
    for l in open(f):
        r = json.loads(l)
        if 'error' in r:
            continue
        for seat, (me, op) in enumerate(((r['a'], r['b']), (r['b'], r['a']))):
            g[(me, op, r['seed'], seat)] = r['m'][seat] - r['m'][1 - seat]
    jobs = [(k[2], k[3], name, opp) for k in g if k[0] == rec and k[1] == opp]
    with ProcessPoolExecutor(11) as ex:
        res = sorted(ex.map(run, jobs), key=lambda r: r[2])
    for r in res:
        print(f"seed {r[0]} seat {r[1]} margin {r[2]:+7.0f} sub50 {g.get(('sub50', opp, r[0], r[1]), 0):+7.0f} armed@ {r[3]:4d} events {r[4]:3d} holds {r[5]}")
