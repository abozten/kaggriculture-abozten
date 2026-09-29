"""Local (home GPU) continuation of the Colab sweep: DSM fine-tunes, then the closed-loop gauntlet.

    python experiments/sub67_seqbc/run_local.py [train|gauntlet|all]

Resumable: finished arms / games are skipped. Progress goes to <RUNS>/local.log (flushed).
"""
import json
import multiprocessing as mp
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
S67 = os.path.join(ROOT, 'submissions', 'submission_67')
RUNS = os.path.join(ROOT, 'experiments', 'runs-20260928T210040Z-1-001', 'runs')
os.environ.setdefault('S67_SRC', os.path.join(S67, 'src'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FINETUNES = ['cnn_d', 'vit_d']
GAUNTLET_ARMS = ['vit_d', 'cnn_d', 'vit', 'cnn']          # priority order
OPPONENTS = {k: os.path.join(S67, 'build', k, 'main.py') for k in ('v4df', 'v2f', 'v4f')}
SEEDS = [910001 + 104729 * i for i in range(12)]
WORKERS = 10
LOG = open(os.path.join(RUNS, 'local.log'), 'a', buffering=1)


def say(*a):
    s = time.strftime('%H:%M:%S ') + ' '.join(map(str, a))
    print(s, flush=True)
    LOG.write(s + '\n')


def train():
    import torch
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    import s67tx as X
    todo = [a for a in FINETUNES if not os.path.exists(os.path.join(RUNS, a + '.json'))]
    if not todo:
        return
    D = X.Data(os.path.join(S67, 'data4'), dev='cuda', styles={0}, threads=8)
    for a in todo:
        say('train', a)
        r = X.train_arm(D, a, X.ARMS[a], RUNS, batch_turns=1024)
        say('trained', a, json.dumps({k: round(v, 4) for k, v in r['final'].items()}))
        torch.cuda.empty_cache()


def gauntlet():
    import s67tx as X
    path = os.path.join(RUNS, 'gauntlet.jsonl')
    done = set()
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line)
            if 'error' not in r:
                done.add((r['arm'], r['opp'], r['seed'], r['seat']))
    arms = [a for a in GAUNTLET_ARMS if os.path.exists(os.path.join(RUNS, a + '.pt'))]
    # arm-major, opponent v4df first, so partial results are already comparable
    jobs = [(a, os.path.join(RUNS, a + '.pt'), o, p, s, seat) for a in arms for o, p in OPPONENTS.items()
            for s in SEEDS for seat in (0, 1) if (a, o, s, seat) not in done]
    say('gauntlet', len(jobs), 'games', 'arms', arms, 'workers', WORKERS)
    t0 = time.time()
    with mp.get_context('spawn').Pool(WORKERS) as pool, open(path, 'a') as f:
        for i, r in enumerate(pool.imap_unordered(X.play, jobs)):
            f.write(json.dumps(r) + '\n'); f.flush()
            if 'error' in r:
                say('ERROR', r['arm'], r['opp'], r['seed'], r['seat'], r['error'][-300:].replace('\n', ' | '))
            elif r.get('opp_errors') or r.get('errors'):
                say('AGENT EXCEPTIONS', json.dumps(r))
            if (i + 1) % 20 == 0 or i + 1 == len(jobs):
                say('%d/%d games %.0fs' % (i + 1, len(jobs), time.time() - t0))


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    try:
        if what in ('train', 'all'):
            train()
        if what in ('gauntlet', 'all'):
            gauntlet()
        say('DONE', what)
    except Exception:
        import traceback
        say('FAILED', traceback.format_exc().replace('\n', ' | '))
        raise
