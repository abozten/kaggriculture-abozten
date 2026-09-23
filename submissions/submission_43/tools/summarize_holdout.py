"""Summarize paired local C++ holdout margins for the packed Sub43 candidate."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "holdout_cpp.jsonl")
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line]
    by_cell = defaultdict(dict)
    for row in rows:
        key = row["seed"], row["opponent"], row["seat"]
        if row["variant"] in by_cell[key]:
            raise ValueError(f"duplicate result: {key} {row['variant']}")
        by_cell[key][row["variant"]] = row
    opponents = sorted({key[1] for key in by_cell})
    seeds = sorted({key[0] for key in by_cell})
    expected = args.seeds * len(opponents) * 2
    if len(seeds) != args.seeds or len(by_cell) != expected:
        raise ValueError(f"incomplete cells: {len(by_cell)}/{expected}, seeds={seeds}")
    if any(set(cell) != {"sub42", "sub43"} for cell in by_cell.values()):
        raise ValueError("each cell needs frozen Sub42 and packed Sub43")
    if any(row["errors"] for cell in by_cell.values() for row in cell.values()):
        raise ValueError("runtime errors present")
    hashes = {cell["sub43"]["artifact_sha256"] for cell in by_cell.values()}
    if len(hashes) != 1:
        raise ValueError("candidate artifact changed during holdout")
    print("candidate_sha256", next(iter(hashes)))
    print("engine", "local rl/engine/core/sim.hpp through cpp_bridge; not official Kaggle")
    print("seeds", len(seeds), "paired_cells", len(by_cell))
    all_pass = True
    for opponent in opponents:
        cells = [cell for key, cell in sorted(by_cell.items()) if key[1] == opponent]
        old = [cell["sub42"]["margin"] for cell in cells]
        new = [cell["sub43"]["margin"] for cell in cells]
        delta = [b - a for a, b in zip(old, new)]
        median = statistics.median(new)
        all_pass &= median >= 500
        print(opponent, "old_median", statistics.median(old), "new_median", median,
              "paired_delta_median", statistics.median(delta),
              "wins", sum(x > 0 for x in new), "ties", sum(x == 0 for x in new),
              "games", len(new))
    print("all_opponents_median_at_least_500", all_pass)


if __name__ == "__main__":
    main()
