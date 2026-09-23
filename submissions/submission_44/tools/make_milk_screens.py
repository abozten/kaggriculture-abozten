"""Create disposable packed variants with a milk-only early-sale minimum."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "dist/main.py").read_text(encoding="utf-8")
old = "prices[item] >= base_price * floor"
if source.count(old) != 1:
    raise RuntimeError("expected one early-sale comparison")
out = ROOT / "research"
out.mkdir(exist_ok=True)
for price in (80, 100, 120, 140, 160, 200):
    replacement = f"prices[item] >= max(base_price * floor, {price} if item == 'MILK' else 0)"
    target = out / f"milk_min_{price}.py"
    target.write_text(source.replace(old, replacement), encoding="utf-8")
    print(target)
