import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Sub43 first-after-drain sale candidate over frozen Sub42.
EXPECTED_SHA256 = "5aa152957991c1c6b842cc7439d34ce1d29c90158bd6b9a2b1c29150dcbcb7f7"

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

def test_packed_tar_archive():
    import tarfile
    subprocess.run([sys.executable, str(ROOT / "tools" / "pack_submission.py")], check=True)
    tar_path = ROOT / "dist" / "submission.tar.gz"
    assert tar_path.exists()
    with tarfile.open(tar_path, "r:gz") as tar:
        names = tar.getnames()
        assert names == ["main.py"]
        content = tar.extractfile("main.py").read()
        assert hashlib.sha256(content).hexdigest() == EXPECTED_SHA256

