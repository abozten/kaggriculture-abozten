"""Recreate isolated review experiments from the immutable Sub44 bundle."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parents[1]
source_path = HERE.parent / "submission_44/dist/main.py"
assert hashlib.sha256(source_path.read_bytes()).hexdigest() == "30decdcafe15e1fcdbe235ace19f9a937ee61864c5c352f64a7dd8e3e981a41f"
source = source_path.read_text()
variants = {
    "strawberry_cap": source.replace("if item == 'MILK':\n            inv", "if item in ('MILK', 'STRAWBERRY'):\n            inv"),
    "egg_cap": source.replace("if item == 'MILK':\n            inv", "if item in ('MILK', 'EGG'):\n            inv"),
    "every_turn": source.replace("if not 24 <= step < 700 or step % 4 != 1:", "if not 24 <= step < 700:"),
    "floor30": source.replace("floor = 0.80 if net_spend == 133 else 0.30 if net_spend == 146 else 0.50", "floor = 0.30"),
    "projected": source.replace("    shed = observation['private']['shed']\n    prices = observation['market']['prices']", "    shed = projected_shed(result, FarmView(observation))\n    prices = observation['market']['prices']"),
    "milk100": source.replace("140 if item == 'MILK' else 0", "100 if item == 'MILK' else 0"),
    "milk120": source.replace("140 if item == 'MILK' else 0", "120 if item == 'MILK' else 0"),
    "milk160": source.replace("140 if item == 'MILK' else 0", "160 if item == 'MILK' else 0"),
}
(HERE / "research").mkdir(exist_ok=True)
for name, text in variants.items():
    (HERE / "research" / (name+".py")).write_text(text)
