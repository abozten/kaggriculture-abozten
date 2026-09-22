"""A/B the premium sale floor against the same live paired cells."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import statistics

from economics_search import OPPONENTS, ROOT, play


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_40_r/floor_benchmark.jsonl")
    args = parser.parse_args()
    seen = {}
    if args.out.exists():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                seen[row["seed"], row["opponent"], row["seat"]] = row
    with args.out.open("a", encoding="utf-8", buffering=1) as out:
        for i in range(args.seeds):
            seed = 410000 + i
            for opponent in OPPONENTS:
                for seat in (0, 1):
                    key = seed, opponent, seat
                    if key in seen: continue
                    mine, theirs, errors, metrics = play(seed, seat, opponent, None, True, "economic_floor")
                    row = dict(seed=seed, opponent=opponent, seat=seat, mine=mine,
                               theirs=theirs, margin=mine - theirs,
                               win_score=1.0 if mine > theirs else 0.5 if mine == theirs else 0.0,
                               errors=errors, metrics=metrics)
                    out.write(json.dumps(row, separators=(",", ":")) + "\n")
                    out.flush()
                    seen[key] = row
            print(f"seed={i+1}/{args.seeds} games={len(seen)}", flush=True)
    prior = ROOT / "submissions/submission_40_r/economic_benchmark.jsonl"
    baseline = {}
    for line in prior.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            baseline[row["seed"], row["opponent"], row["seat"], row["policy"]] = row
    paired = []
    for key, row in seen.items():
        old = baseline.get((*key, "candidate"))
        if old: paired.append((row["margin"] - old["margin"], row["win_score"] - old["win_score"]))
    if paired:
        print("floor removal paired count", len(paired), "mean margin", round(statistics.mean(x[0] for x in paired), 1),
              "win flips", sum(x[1] > 0 for x in paired), "loss flips", sum(x[1] < 0 for x in paired), flush=True)


if __name__ == "__main__":
    main()
