"""Summarize paired official-interpreter margins for the route candidate."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--allow-incomplete", action="store_true", help="For an interrupted screen")
    args = ap.parse_args()
    cells = defaultdict(dict)
    for path in args.files:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            assert row["engine"] == "official-direct"
            assert row["statuses"] == ["DONE", "DONE"] and row["mpc_errors"] == 0
            key = row["seed"], row["opponent"], row["seat"]
            variant = "candidate" if row["variant"] == "sub45" else row["variant"]
            assert variant not in cells[key], f"duplicate {key} {variant}"
            cells[key][variant] = row["margin"]
    missing = [k for k, v in cells.items() if set(v) != {"sub44", "candidate"}]
    if missing and not args.allow_incomplete:
        raise SystemExit(f"Incomplete pairs: {missing[:5]}")
    for key in missing:
        del cells[key]
    by_opp = defaultdict(list)
    by_seed = defaultdict(list)
    for (seed, opponent, seat), pair in cells.items():
        delta = pair["candidate"] - pair["sub44"]
        by_opp[opponent].append(delta)
        by_seed[seed].append(delta)
    result = {"cells": len(cells), "incomplete_cells_skipped": len(missing),
              "mean_delta": mean(v for a in by_opp.values() for v in a),
              "median_delta": median(v for a in by_opp.values() for v in a),
              "by_opponent": {k: {"n": len(v), "mean": mean(v), "negative": sum(x < 0 for x in v)}
                              for k, v in sorted(by_opp.items())},
              "by_seed": {str(k): {"n": len(v), "mean": mean(v)} for k, v in sorted(by_seed.items())}}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
