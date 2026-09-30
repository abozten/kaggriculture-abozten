"""Register the Colab latest-agents packages and run the fast GPU gauntlet vs the live worker_hybrid and vit2.

    python experiments/sub67_latestbc/gauntlet_latest.py [review_results.zip] [n_seeds=24]

Each packages/<arm>/main.py in the zip becomes submissions/submission_67/build/lt_<arm>/main.py (s67_lt_<arm>).
Games: every candidate vs s67_whyb and s67_vit2, n_seeds x both seats (bgauntlet seeds), then bgsum.
"""
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'submissions' / 'submission_67' / 'build'
zpath = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / 'Downloads' / 'review_results.zip'
n = sys.argv[2] if len(sys.argv) > 2 else '24'
names = []
with zipfile.ZipFile(zpath) as z:
    for m in z.namelist():
        p = Path(m)
        if len(p.parts) == 3 and p.parts[0] == 'packages' and p.name == 'main.py':
            out = BUILD / ('lt_' + p.parts[1]) / 'main.py'
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(m))
            names.append('s67_lt_' + p.parts[1])
assert names, f'no packages/<arm>/main.py in {zpath}'
print('candidates:', names, flush=True)
out = ROOT / 'experiments' / 'sub67_latestbc' / 'bg' / 'latest1.jsonl'
out.parent.mkdir(exist_ok=True)
subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'submissions' / 'submission_67' / 'tools' / 'bgauntlet.py'), str(out),
                ','.join(names), 's67_whyb,s67_vit2', n, '6', '424243', '8'], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'experiments' / 'sub67_mmpqbc' / 'bgsum.py'), str(out), ','.join(names)],
               check=True)
