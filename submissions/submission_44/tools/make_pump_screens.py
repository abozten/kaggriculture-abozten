"""Create disposable packed policy variants for the premium-backlog pump gate."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "dist/main.py").read_text(encoding="utf-8")
old = "_premium_waiting >= 15"
if source.count(old) != 1:
    raise RuntimeError("expected one pump-backlog gate")
out = ROOT / "research"
out.mkdir(exist_ok=True)
for limit in (30, 60, 100, 9999):
    target = out / f"pump_backlog_{limit}.py"
    target.write_text(source.replace(old, f"_premium_waiting >= {limit}"), encoding="utf-8")
    print(target)
