"""Paired gauntlet: MMPQ fine-tunes vs worker_hybrid (upload 56702236) and vit2 (upload 56681334).

Seeds = the entitybc holdout seeds (16), both seats, 1 s actTimeout (evaluate.play). Resumable.
Usage: python experiments/sub67_mmpqbc/gauntlet.py [workers] [--arms mm_s2,mm_s0] [--seeds N]
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EBC = ROOT / 'experiments' / 'sub67_entitybc'
sys.path.insert(0, str(EBC))
import evaluate as E  # noqa: E402

OPPS = {'worker_hybrid': EBC / 'review_results_20260930' / 'packages' / 'worker_hybrid' / 'main.py',
        'vit2': ROOT / 'submissions' / 'submission_67' / 'build' / 'vit2' / 'main.py'}
OUT = HERE / 'gauntlet' / 'games.jsonl'


def report():
    rows = {}
    for line in OUT.read_text().splitlines():
        r = json.loads(line)
        rows[(r['arm'], r['opp'], r['seed'], r['seat'])] = r
    out = {}
    for arm, opp in sorted({k[:2] for k in rows}):
        valid = [r for k, r in rows.items() if k[:2] == (arm, opp) and r.get('valid')]
        by_seed = {}
        for r in valid:
            by_seed.setdefault(r['seed'], []).append(r['me'] - r['them'])
        per_seed = [np.mean(v) for v in by_seed.values() if len(v) == 2]
        margins = [r['me'] - r['them'] for r in valid]
        s = dict(games=len(valid), wins=float(sum((m > 0) + .5 * (m == 0) for m in margins)),
                 seeds=len(per_seed), seeds_won=int(sum(m > 0 for m in per_seed)),
                 own=float(np.mean([r['me'] for r in valid])) if valid else None,
                 ms_max=max((r['ms_max'] for r in valid), default=None))
        if len(per_seed) >= 2:
            boot = np.random.default_rng(19).choice(per_seed, (10000, len(per_seed))).mean(1)
            s.update(mean=float(np.mean(per_seed)), ci95=[float(x) for x in np.quantile(boot, [.025, .975])])
        out[f'{arm} vs {opp}'] = s
    (OUT.parent / 'summary.json').write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('workers', nargs='?', type=int, default=6)
    ap.add_argument('--arms', default='mm_s2,mm_s0')
    ap.add_argument('--seeds', type=int, default=16)
    a = ap.parse_args()
    seeds = json.loads((EBC / 'review_results_20260930' / 'holdout.manifest.json').read_text())['seeds'][:a.seeds]
    arms = {n: HERE / 'packages' / n / 'main.py' for n in a.arms.split(',')}
    E.run(OUT, arms, OPPS, seeds, workers=a.workers)
    report()
