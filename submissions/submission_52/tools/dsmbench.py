#!/usr/bin/env python3
"""DSM bench: the DSM proxy (pdF24_<ep>: DSM's own tape + feed guard, sub 59) against OPP in the 100
recorded DSM worlds of submission_59/runs/px_pick.json, shops 1-6 pinned as in sub 59's K=6 depth run
(the `base` of submission_61/tools/shopsens.py). Sub 58 (xtb_ridge4) scores -$10.9k, 4/100 wins there.

    python submissions/submission_52/tools/dsmbench.py OPP[,OPP2] [N=100]

OPP: any gauntlet registry name (sub 52 builds are s52_<name>). Prints OPP's margin vs the proxy.
Rows go to submission_61/runs/ss_base_<OPP>.jsonl (resumable).
"""
import json, os, statistics as S, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_61', 'tools'))
import shopsens as SS  # noqa: E402


def main():
    opps = sys.argv[1].split(',')
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    pick = json.load(open(os.path.join(SS.S59, 'px_pick.json'), encoding='utf-8'))
    base = {}
    for l in open(os.path.join(SS.S59, 'dp_6_xtb_ridge4.jsonl'), encoding='utf-8'):
        r = json.loads(l)
        base[r['seed']] = r['shops']
    pick = [x for x in pick if x['seed'] in base][:n]
    ref = None
    for opp in opps:
        rows, _ = SS.run('base', opp, pick, base)
        m = {s: -v for s, v in rows.items()}      # OPP's margin (rows are DSM minus OPP)
        line = '%-16s n=%3d  margin vs DSM %+6.2fk ± %.2fk  wins %3d' % (
            opp, len(m), S.mean(m.values()) / 1e3, S.stdev(m.values()) / len(m) ** .5 / 1e3, sum(v > 0 for v in m.values()))
        if ref is None:
            ref = m
        else:
            d = [m[s] - ref[s] for s in m if s in ref]
            line += '   vs %s %+6.2fk ± %.2fk' % (opps[0], S.mean(d) / 1e3, S.stdev(d) / len(d) ** .5 / 1e3)
        print(line, flush=True)


if __name__ == '__main__':
    main()
