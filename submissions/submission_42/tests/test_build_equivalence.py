import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Sub42 v4 (Sub40C-lite): market-only shadow controller. Workers frozen to the
# parent action; MUST sells clamped to availability; no marginal deferral.
EXPECTED_SHA256 = "e041c6f76b7a1f60ac196532c1a88b95ad7e80c7f689b29eca8e366e08cb9673"

def test_bundle_matches_original_snapshot():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_submission.py")], check=True)
    data = (ROOT / "dist" / "main.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED_SHA256

def test_bundle_last_callable_is_agent():
    import ast
    tree = ast.parse((ROOT / "dist" / "main.py").read_text(encoding="utf-8"))
    funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert funcs[-1] == "agent", f"Last function in bundle is {funcs[-1]}, expected 'agent'"

def test_modular_entrypoint_imports():
    sys.path.insert(0, str(ROOT / "src"))
    try:
        import kaggriculture
        assert callable(kaggriculture.agent)
        assert hasattr(kaggriculture.agent, "telemetry")
    finally:
        sys.path.pop(0)
