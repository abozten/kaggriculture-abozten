"""Write the engine and replay hashes for the fixed eight-game pilot."""
import hashlib
import importlib.util
import json
from pathlib import Path

import kaggle_environments

ROOT = Path(__file__).resolve().parents[3]
EPISODES = (111328241, 111330460, 111350411, 111363733,
            111375982, 111386380, 111571687, 111585071)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    engine = Path(importlib.util.find_spec("kaggle_environments").origin).parent / "envs/kaggriculture/kaggriculture.py"
    paths = [ROOT / "replays/dsm" / f"episode-{ep}-replay.json" for ep in EPISODES]
    configs = [json.loads(path.read_text(encoding="utf-8"))["configuration"] for path in paths]
    if any(config != configs[0] for config in configs[1:]):
        raise ValueError("Replay configurations differ; do not pool them")
    report = {"kaggle_environments_version": kaggle_environments.__version__,
              "engine_sha256": digest(engine), "configuration": configs[0],
              "replay_sha256": {path.name: digest(path) for path in paths}}
    out = ROOT / "submissions/submission_56/runs/provenance.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
