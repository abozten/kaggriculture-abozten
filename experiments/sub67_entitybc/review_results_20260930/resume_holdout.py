"""Complete the archived 16-seed packaged-policy holdout without changing its inputs."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate as E

OPP = HERE.parent.parent / 'sub67_seqbc' / 'kagg_s67' / 'opponents'
manifest = json.loads((HERE / 'holdout.manifest.json').read_text())
candidates = {
    'tile_vit': HERE / 'packages' / 'tile_vit' / 'main.py',
    'worker_hybrid': HERE / 'packages' / 'worker_hybrid' / 'main.py',
    'frozen_vit': OPP / 'vit_main.py',
}
opponents = {name: OPP / (name + '_main.py') for name in manifest['opponents']}

if __name__ == '__main__':
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    E.run(HERE / 'holdout.jsonl', candidates, opponents, manifest['seeds'], workers=workers)
