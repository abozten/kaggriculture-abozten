"""Large paired re-rank of clone builds on the batched runner (tools/bgauntlet.py).

    python submissions/submission_67/tools/rerank.py run OUT.jsonl CANDS FIELD N_RR N_FIELD [procs=6] [threads=8] [base]
    python submissions/submission_67/tools/rerank.py report OUT.jsonl

CANDS play a both-seat round robin on N_RR seeds and each meets every FIELD agent on the first N_FIELD of the same
seeds (common random numbers). Jobs are interleaved seed-major, so a stopped run is still balanced. Resumable.
report pairs by seed (both seats averaged into one world), since seat-swapped games are strongly correlated.
"""
import itertools, json, math, os, statistics as S, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def jobs_for(cands, field, n_rr, n_field, base):
    seeds = [base + 104729 * i for i in range(max(n_rr, n_field))]
    jobs = []
    for i, s in enumerate(seeds):
        if i < n_rr:
            for a, b in itertools.combinations(cands, 2):
                jobs += [(a, b, s), (b, a, s)]
        if i < n_field:
            for c in cands:
                for f in field:
                    jobs += [(c, f, s), (f, c, s)]
    return jobs


def load(out):
    rows = []
    for l in open(out):
        r = json.loads(l)
        if 'error' not in r:
            rows.append(r)
    return rows


def world_margins(rows, x, y):
    """seed -> mean margin of x vs y over the seats played"""
    d = {}
    for r in rows:
        if {r['a'], r['b']} != {x, y}:
            continue
        i = 0 if r['a'] == x else 1
        d.setdefault(r['seed'], []).append(r['m'][i] - r['m'][1 - i])
    return {s: S.mean(v) for s, v in d.items()}


def ci(v):
    if len(v) < 2:
        return float('nan')
    return 1.96 * S.stdev(v) / math.sqrt(len(v))


def report(out):
    rows = load(out)
    names = sorted({r['a'] for r in rows} | {r['b'] for r in rows})
    cands = sorted(n for n in names if n.startswith('s67_'))
    field = [n for n in names if n not in cands]
    print('%d games' % len(rows))
    print('\nhead-to-head (row minus column; per-world mean over seats, 95% CI; W/L/T by game)')
    for x, y in itertools.combinations(cands, 2):
        wm = world_margins(rows, x, y)
        v = list(wm.values())
        g = [r for r in rows if {r['a'], r['b']} == {x, y}]
        w = sum((r['m'][0] > r['m'][1]) == (r['a'] == x) and r['m'][0] != r['m'][1] for r in g)
        t = sum(r['m'][0] == r['m'][1] for r in g)
        print('  %-10s vs %-10s worlds %3d  margin %+7.0f +- %5.0f   games %d-%d-%d' %
              (x, y, len(v), S.mean(v) if v else 0, ci(v), w, len(g) - w - t, t))
    if field:
        print('\nfield (margin per world; paired differences use the same seeds)')
        per = {}
        for c in cands:
            for f in field:
                wm = world_margins(rows, c, f)
                per[c, f] = wm
                v = list(wm.values())
                g = [r for r in rows if {r['a'], r['b']} == {c, f}]
                w = sum((r['m'][0] > r['m'][1]) == (r['a'] == c) and r['m'][0] != r['m'][1] for r in g)
                print('  %-10s vs %-12s worlds %3d  margin %+7.0f +- %5.0f   wins %d/%d' %
                      (c, f, len(v), S.mean(v) if v else 0, ci(v), w, len(g)))
        print('\nfield pooled, paired vs %s' % cands[0])
        for c in cands:
            tot = {}
            for f in field:
                for s, m in per[c, f].items():
                    tot.setdefault(s, []).append(m)
            if c == cands[0]:
                ref = {s: S.mean(v) for s, v in tot.items() if len(v) == len(field)}
                print('  %-10s pooled margin %+7.0f +- %5.0f (%d worlds)' % (c, S.mean(ref.values()), ci(list(ref.values())), len(ref)))
                continue
            me = {s: S.mean(v) for s, v in tot.items() if len(v) == len(field)}
            d = [me[s] - ref[s] for s in me if s in ref]
            print('  %-10s pooled margin %+7.0f   minus %s: %+6.0f +- %5.0f (%d worlds)' %
                  (c, S.mean(me.values()), cands[0], S.mean(d) if d else 0, ci(d), len(d)))


def main():
    if sys.argv[1] == 'report':
        return report(sys.argv[2])
    out, cands, field = sys.argv[2], sys.argv[3].split(','), [f for f in sys.argv[4].split(',') if f]
    n_rr, n_field = int(sys.argv[5]), int(sys.argv[6])
    procs = int(sys.argv[7]) if len(sys.argv) > 7 else 6
    threads = int(sys.argv[8]) if len(sys.argv) > 8 else 8
    base = int(sys.argv[9]) if len(sys.argv) > 9 else 7100003
    jobs = jobs_for(cands, field, n_rr, n_field, base)
    done = set()
    if os.path.exists(out):
        done = {(r['a'], r['b'], r['seed']) for r in load(out)}
    jobs = [j for j in jobs if j not in done]
    import bgauntlet as BG
    # round-robin split across procs keeps each process's job mix (and so its GPU batches) similar
    BG.run_jobs(jobs, out, procs, threads, ' rerank')


if __name__ == '__main__':
    main()
