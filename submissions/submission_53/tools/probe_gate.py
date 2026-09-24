"""Front-run detector calibration: python tools/probe_gate.py CAND OPP1,OPP2 N_SEEDS [seed_base]
Per opponent: final front-run damage and the step each threshold is first crossed (both seats)."""
import contextlib, io, os, sys, statistics as S
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gauntlet_fast as GF
TH = (500, 1000, 1500, 3000, 5000)
CK = (264, 336, 408, 480, 552)


def job(x):
    cand, opp, seed, seat = x
    a = GF._agent(cand); b = GF._agent(opp); G = a.__globals__
    cross = {}

    def wrap(obs, cfg=None):
        r = a(obs, cfg)
        st = G['_PX_STATES'].get(int(obs['player']))
        if st:
            if int(obs['step']) in CK:
                cross['ck%d' % int(obs['step'])] = (st['fr_n'], round(st['fr_dmg']))
            for t in TH:
                if t not in cross and st['fr_dmg'] >= t:
                    cross[t] = int(obs['step'])
        return r
    agents = [wrap, b] if seat == 0 else [b, wrap]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        m, _, _ = GF.rollout(agents, seed)
    st = G['_PX_STATES'][seat]
    return opp, st['fr_dmg'], st['fr_n'], cross


if __name__ == "__main__":
    cand, opps, n = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3])
    base = int(sys.argv[4]) if len(sys.argv) > 4 else 5500001
    jobs = [(cand, o, base + 7919 * i, s) for o in opps for i in range(n) for s in (0, 1)]
    res = {}
    with ProcessPoolExecutor(11) as ex:
        for opp, dmg, nfr, cross in ex.map(job, jobs):
            res.setdefault(opp, []).append((dmg, nfr, cross))
    for opp, rs in res.items():
        line = f"{opp:10s} dmg med {S.median(r[0] for r in rs):7.0f} min {min(r[0] for r in rs):7.0f} max {max(r[0] for r in rs):7.0f} events {S.median(r[1] for r in rs):4.0f} |"
        for t in TH:
            steps = [r[2].get(t) for r in rs]
            hit = [x for x in steps if x is not None]
            line += f" >{t}: {len(hit)}/{len(rs)} med step {S.median(hit) if hit else '-'}"
        print(line, flush=True)
        for c in CK:
            v = [r[2].get('ck%d' % c, (0, 0)) for r in rs]
            print(f"      step {c}: events {sorted(x[0] for x in v)}  dmg med {S.median(x[1] for x in v):.0f}", flush=True)
