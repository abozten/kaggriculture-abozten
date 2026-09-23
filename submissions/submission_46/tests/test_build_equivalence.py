import ast
import hashlib
import importlib.util
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "7656f9643d646057e98e6771ca8b5f5e48a5391f0b2e67c3149af1c1dc60acc0"


def test_bundle_matches_validated_snapshot():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_submission.py")], check=True)
    data = (ROOT / "dist" / "main.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED_SHA256


def test_bundle_last_callable_is_agent():
    tree = ast.parse((ROOT / "dist" / "main.py").read_text(encoding="utf-8"))
    funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert funcs[-1] == "agent", f"Last function in bundle is {funcs[-1]}, expected 'agent'"


def test_bundle_exports_callable_agent():
    path = ROOT / "dist" / "main.py"
    spec = importlib.util.spec_from_file_location("packed_main", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert callable(mod.agent)
    assert hasattr(mod.agent, "telemetry")


def test_modular_entrypoint_imports():
    sys.path.insert(0, str(ROOT / "src"))
    try:
        import kaggriculture
        assert callable(kaggriculture.agent)
        assert hasattr(kaggriculture.agent, "telemetry")
    finally:
        sys.path.pop(0)


def test_archive_contains_exact_root_agent():
    with tarfile.open(ROOT / "dist/submission.tar.gz", "r:gz") as archive:
        assert archive.getnames() == ["main.py"]
        assert archive.extractfile("main.py").read() == (ROOT / "dist/main.py").read_bytes()

