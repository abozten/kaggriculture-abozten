import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Sub41 fork: gated wheat pump (max 40, conf>0.5, $1/unit hurdle, premium-backlog
# skip) + per-product premium sale floors. Rebuilt 2026-09-22 after loss
# ep.112014364 vs mtmr_s1 (gold, 3032). Original sub40 snapshot was
# 632fbc611ece52c51ff2adcf3e7e44714c5d6e6a5435bbdf37b9a18df4f60b8a.
EXPECTED_SHA256 = "e2e1d7d0f75d08d1116b7d7d2dbe22b6e48377056770b3c9d808141b9d77316e"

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

