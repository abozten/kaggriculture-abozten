import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "cb118d9e8627b677b13889ab6b04f8defb8b100db43980d12259582b7ee14511"

def test_bundle_matches_original_snapshot():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_submission.py")], check=True)
    data = (ROOT / "dist" / "main.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED_SHA256

def test_modular_entrypoint_imports():
    sys.path.insert(0, str(ROOT / "src"))
    try:
        import kaggriculture
        assert callable(kaggriculture.agent)
        assert hasattr(kaggriculture.agent, "telemetry")
    finally:
        sys.path.pop(0)
