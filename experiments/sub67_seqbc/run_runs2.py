"""Local closed-loop gauntlet for the Colab runs2 arms (vit2, vit2_m), same jobs/rows as the notebook.

    python experiments/sub67_seqbc/run_runs2.py [workers=8]

Resumable (rows in <RUNS>/gauntlet.jsonl), progress in <RUNS>/local.log (flushed).
"""
import json
import multiprocessing as mp
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
S67 = os.path.join(ROOT, 'submissions', 'submission_67')
RUNS = os.path.join(HERE, 'runs2-20260929T142659Z-1-001', 'runs2')
os.environ.setdefault('S67_SRC', os.path.join(S67, 'src'))
sys.path.insert(0, HERE)

# (label, arm .pt, style slot): 0 = DSM, 2 = M & M & P & Q; vit = the live submission (control)
ARMS = [('vit', 'vit', 0), ('vit2', 'vit2', 0), ('vit2@mmpq', 'vit2', 2), ('vit2_m', 'vit2_m', 2)]
# style-2 arms settled after the v4df block (-$3-4k/g vs vit); vit vs the vit build is a self-mirror
ARMS_BY_OPP = {'v4df': ARMS, 'vit': ARMS[1:2], 'v2f': ARMS[:2], 'v4f': ARMS[:2]}
OPP_DIR = os.path.join(HERE, 'kagg_s67', 'opponents')
OPPONENTS = [(k, os.path.join(OPP_DIR, k + '_main.py')) for k in ('v4df', 'vit', 'v2f', 'v4f')]   # priority order
SEEDS = [910001 + 104729 * i for i in range(12)]
LOG = open(os.path.join(RUNS, 'local.log'), 'a', buffering=1)


def say(*a):
    s = time.strftime('%H:%M:%S ') + ' '.join(map(str, a))
    print(s, flush=True)
    LOG.write(s + '\n')


def main():
    import s67tx as X
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    path = os.path.join(RUNS, 'gauntlet.jsonl')
    done = set()
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line)
            if 'error' not in r:
                done.add((r['arm'], r['opp'], r['seed'], r['seat']))
    # opponent-major, then seed: every arm has v4df worlds first, so a partial run is already paired
    jobs = [(lab, os.path.join(RUNS, a + '.pt'), o, p, s, seat, st) for o, p in OPPONENTS for s in SEEDS
            for lab, a, st in ARMS_BY_OPP[o] for seat in (0, 1) if (lab, o, s, seat) not in done]
    say('gauntlet', len(jobs), 'games', 'arms', [a[0] for a in ARMS], 'workers', workers)
    t0 = time.time()
    with mp.get_context('spawn').Pool(workers) as pool, open(path, 'a') as f:
        for i, r in enumerate(pool.imap_unordered(X.play, jobs)):
            f.write(json.dumps(r) + '\n'); f.flush()
            if 'error' in r:
                say('ERROR', r['arm'], r['opp'], r['seed'], r['seat'], r['error'][-300:].replace('\n', ' | '))
            elif r.get('opp_errors') or r.get('errors'):
                say('AGENT EXCEPTIONS', json.dumps(r))
            if (i + 1) % 16 == 0 or i + 1 == len(jobs):
                say('%d/%d games %.0fs' % (i + 1, len(jobs), time.time() - t0))
    say('DONE')


if __name__ == '__main__':
    main()
