"""DSM bench on the batched runner: submission_52/tools/dsmbench.py (DSM proxy pdF24_<ep> vs OPP in the 100 recorded
DSM worlds, shops 1-6 pinned as sub 61's `base`), with the clones' nets batched on the GPU (tools/bgauntlet.py).

    python submissions/submission_67/tools/bdsmbench.py OPP[,OPP2] [N=100] [procs=6] [threads=8]

Rows -> submission_67/validation/dsmb_<OPP>.jsonl (resumable). Prints OPP's margin vs the proxy; with several OPPs,
also each one paired against the first.
"""
import json, os, statistics as S, sys

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(S67))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_61', 'tools'))
sys.path.insert(0, HERE)
import shopsens as SS  # noqa: E402
import bgauntlet as BG  # noqa: E402


def run(opp, pick, base, procs, threads):
    seqs = {x['seed']: SS.variant(base[x['seed']], 'base', x['seed']) for x in pick}
    out = os.path.join(S67, 'validation', 'dsmb_%s.jsonl' % opp)
    sp = out.replace('.jsonl', '_shops.json')
    json.dump({str(k): q for k, q in seqs.items()}, open(sp, 'w'))
    jobs = []
    for x in pick:
        j = [None, None, x['seed']]; j[x['dsm_seat']] = 'pdF24_%d' % x['ep']; j[x['opp_seat']] = opp; jobs.append(tuple(j))
    done = {}
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'm' in r:
                done[r['seed']] = r
    todo = [j for j in jobs if j[2] not in done]
    if todo:
        os.environ['SHOP_SEQ'] = sp          # read by shopsens.patch in each worker (spawned workers inherit it)
        for r in BG.run_jobs(todo, out, procs, threads, ' dsm bench', init='shopsens:patch'):
            if 'm' in r:
                done[r['seed']] = r
    rows = {}
    for x in pick:
        r = done.get(x['seed'])
        if r is None:
            continue
        assert r['shops'] == seqs[x['seed']], (opp, x['seed'], r['shops'], seqs[x['seed']])
        rows[x['seed']] = r['m'][x['opp_seat']] - r['m'][x['dsm_seat']]      # OPP's margin
    return rows


def main():
    opps = sys.argv[1].split(',')
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    procs = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    threads = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    pick = json.load(open(os.path.join(SS.S59, 'px_pick.json'), encoding='utf-8'))
    base = {}
    for l in open(os.path.join(SS.S59, 'dp_6_xtb_ridge4.jsonl'), encoding='utf-8'):
        r = json.loads(l)
        base[r['seed']] = r['shops']
    pick = [x for x in pick if x['seed'] in base][:n]
    ref = None
    for opp in opps:
        m = run(opp, pick, base, procs, threads)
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
