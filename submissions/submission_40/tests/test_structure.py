import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_large_payloads_are_not_in_python_source():
    py_files = list((ROOT / "src").rglob("*.py"))
    biggest = max(p.stat().st_size for p in py_files)
    assert biggest < 500_000, f"Python source still too large: {biggest} bytes"

def test_current_layer_is_separate():
    p = ROOT / "src" / "kaggriculture" / "layers" / "sub40c.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    assert any(isinstance(n, ast.FunctionDef) and n.name == "_sub40c_compile_orders" for n in tree.body)
    assert any(isinstance(n, ast.FunctionDef) and n.name == "agent" for n in tree.body)
