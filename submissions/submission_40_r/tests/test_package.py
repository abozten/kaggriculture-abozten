"""Checks for the Kaggle package and modular entrypoint."""

import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
BASELINE_SHA256 = "e2e1d7d0f75d08d1116b7d7d2dbe22b6e48377056770b3c9d808141b9d77316e"


def test_packer_produces_root_main_with_known_behavior():
    subprocess.run([sys.executable, str(ROOT / "tools/pack_kaggle.py")], check=True)
    data = (ROOT / "dist/main.py").read_bytes()
    assert hashlib.sha256((ROOT.parent / "submission_40/dist/main.py").read_bytes()).hexdigest() == BASELINE_SHA256
    assert b"def candidate_agent(" in data
    first_hash = hashlib.sha256(data).hexdigest()
    subprocess.run([sys.executable, str(ROOT / "tools/pack_kaggle.py")], check=True)
    assert hashlib.sha256((ROOT / "dist/main.py").read_bytes()).hexdigest() == first_hash
    with tarfile.open(ROOT / "dist/submission.tar.gz", "r:gz") as archive:
        assert archive.getnames() == ["main.py"]
        assert archive.extractfile("main.py").read() == data


def test_development_and_packed_agents_load():
    subprocess.run([sys.executable, str(ROOT / "tools/pack_kaggle.py")], check=True)
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from kaggriculture import agent
        assert callable(agent)
        assert hasattr(agent, "telemetry")
    finally:
        sys.path.pop(0)
    spec = importlib.util.spec_from_file_location("submission_40_r_packed", ROOT / "dist/main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.agent)
