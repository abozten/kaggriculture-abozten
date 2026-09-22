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


def test_sub42_layer_is_override_only():
    """The v1 worker graft must stay dead: no inventory interference."""
    p = ROOT / "src" / "kaggriculture" / "layers" / "sub42.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert "_sub42_route_override" in names
    assert names[-1] == "agent", f"Last function in sub42.py is {names[-1]}, expected 'agent'"
    src = p.read_text(encoding="utf-8")
    assert "_SUB40C_PARENT = agent" in src
    for banned in ("PICKUP", "BUILD_PASTURE", "BUILD_COOP", '"FEED"', '"CARE"',
                   "BUY_ANIMAL", "DIG", "_goose_census"):
        assert banned not in src, f"surgery must not contain {banned} (probe-proven harmful)"
