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


def test_lite_mode_present():
    p = ROOT / "src" / "kaggriculture" / "layers" / "sub40c.py"
    src = p.read_text(encoding="utf-8")
    assert "LITE_MODE = True" in src


def test_sub46_market_preserves_worker_policy():
    """Market layer: sub46 must not issue physical tile/animal actions."""
    p = ROOT / "src" / "kaggriculture" / "layers" / "sub46.py"
    src = p.read_text(encoding="utf-8")
    assert "_SUB40C_PARENT = agent" in src
    for banned in (
        "PICKUP", "BUILD_", '"FEED"', '"CARE"', "BUY_ANIMAL", "DIG",
        "router_state", "_V9_HERD", "players[", "_goose_census",
    ):
        assert banned not in src, f"sub46 market rules must not contain {banned}"


def test_sub46_has_router_hook():
    p = ROOT / "src" / "kaggriculture" / "layers" / "sub46.py"
    src = p.read_text(encoding="utf-8")
    assert "_RL_CONTEXT_POLICY" in src
    assert "_IMPL.chassis.router = _rl_context_router" in src

