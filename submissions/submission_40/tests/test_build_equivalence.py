import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "66c91f0f593937e9d93dedfb9581b31468ea51f155cd788f6db189872a0c0875"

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
