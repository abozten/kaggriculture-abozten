import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Sub45 opening-conditioned sale candidate over frozen Sub42 with a 100-coin sequential milk hurdle.
EXPECTED_SHA256 = "bbb14a1574e30994b2ac644206c133ac00813b8e8a1c7f5270f9b2eeb6d4b5f6"

def test_bundle_matches_validated_snapshot():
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


def test_archive_contains_exact_root_agent():
    import tarfile
    with tarfile.open(ROOT / "dist/submission.tar.gz", "r:gz") as archive:
        assert archive.getnames() == ["main.py"]
        assert archive.extractfile("main.py").read() == (ROOT / "dist/main.py").read_bytes()
