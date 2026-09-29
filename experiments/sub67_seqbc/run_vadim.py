"""vit2 played as Vadim Vasilenko's style slot (4) vs the live vit2 build (style 0). Resumable, flushed log.
    python experiments/sub67_seqbc/run_vadim.py [workers=8]"""
import json, multiprocessing as mp, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
S67 = os.path.join(ROOT, 'submissions', 'submission_67')
RUNS = os.path.join(HERE, 'runs2-20260929T142659Z-1-001', 'runs2')
os.environ.setdefault('S67_SRC', os.path.join(S67, 'src'))
sys.path.insert(0, HERE)
OPP = os.path.join(S67, 'build', 'vit2', 'main.py')
SEEDS = [920001 + 104729 * i for i in range(12)]
OUT = os.path.join(HERE, 'vadim_gauntlet.jsonl')
LOG = open(os.path.join(HERE, 'vadim.log'), 'a', buffering=1)
def say(*a):
    s = time.strftime('%H:%M:%S ') + ' '.join(map(str, a)); print(s, flush=True); LOG.write(s + '\n')
def main():
    import s67tx as X
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            r = json.loads(l)
            if 'error' not in r: done.add((r['arm'], r['seed'], r['seat']))
    jobs = [(a, os.path.join(RUNS, 'vit2.pt'), 'vit2live', OPP, s, seat, st)
            for s in SEEDS for a, st in (('vit2@vadim', 4),) for seat in (0, 1) if (a, s, seat) not in done]
    say('vadim gauntlet', len(jobs), 'games')
    t0 = time.time()
    with mp.get_context('spawn').Pool(workers) as pool, open(OUT, 'a') as f:
        for i, r in enumerate(pool.imap_unordered(X.play, jobs)):
            f.write(json.dumps(r) + '\n'); f.flush()
            if 'error' in r: say('ERROR', r['seed'], r['seat'], r['error'][-300:].replace('\n', ' | '))
            say('%d/%d %.0fs me-them=%s' % (i + 1, len(jobs), time.time() - t0, round(r.get('me', 0) - r.get('them', 0))))
    say('DONE')
if __name__ == '__main__':
    main()
