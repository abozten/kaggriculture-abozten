"""Head-to-head: packaged worker_hybrid vs vit2 (sub 67 upload 56681334 build), holdout + dev seeds, both seats."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate as E

VIT2 = HERE.parents[2] / 'submissions' / 'submission_67' / 'build' / 'vit2' / 'main.py'
OUT = HERE / 'vs_vit2' / 'games.jsonl'


def seeds():
    hold = json.loads((HERE / 'holdout.manifest.json').read_text())['seeds']
    dev = json.loads((HERE / 'development.manifest.json').read_text())['seeds']
    return hold + dev


def report():
    rows = {}
    for line in OUT.read_text().splitlines():
        r = json.loads(line)
        rows[(r['seed'], r['seat'])] = r
    valid = [r for r in rows.values() if r.get('valid')]
    by_seed = {}
    for r in valid:
        by_seed.setdefault(r['seed'], []).append(r['me'] - r['them'])
    per_seed = [np.mean(v) for v in by_seed.values() if len(v) == 2]
    margins = [r['me'] - r['them'] for r in valid]
    out = dict(games=len(valid), invalid=len(rows) - len(valid),
               wins=float(sum((m > 0) + .5 * (m == 0) for m in margins)),
               seat_identical=sum(len(set(v)) == 1 for v in by_seed.values() if len(v) == 2),
               complete_seeds=len(per_seed), seeds_won=int(sum(m > 0 for m in per_seed)))
    if len(per_seed) >= 2:
        boot = np.random.default_rng(19).choice(per_seed, (10000, len(per_seed))).mean(1)
        out.update(mean=float(np.mean(per_seed)), median=float(np.median(per_seed)),
                   ci95=[float(x) for x in np.quantile(boot, [.025, .975])])
    out['per_seed'] = {str(s): float(np.mean(v)) for s, v in by_seed.items()}
    (OUT.parent / 'summary.json').write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != 'per_seed'}, indent=2), flush=True)


if __name__ == '__main__':
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    E.run(OUT, {'worker_hybrid': HERE / 'packages' / 'worker_hybrid' / 'main.py'},
          {'vit2': VIT2}, seeds(), workers=workers)
    report()
