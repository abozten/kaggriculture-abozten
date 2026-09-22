"""Paired live-opponent check of modular economic fixes against frozen Sub40."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import random
import statistics

from economics_search import OPPONENTS, ROOT, bootstrap_lower, play


def _play_job(job):
    seed, opponent, seat, policy = job
    mine, theirs, errors, metrics = play(seed, seat, opponent, None,
                                         policy == "candidate", "economic")
    return dict(stage="economic", policy=policy, seed=seed,
                opponent=opponent, seat=seat, mine=mine, theirs=theirs,
                margin=mine - theirs,
                win_score=1.0 if mine > theirs else 0.5 if mine == theirs else 0.0,
                errors=errors, metrics=metrics)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--start", type=int, default=410000)
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_40_r/economic_benchmark.jsonl")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    previous = []
    if args.out.exists():
        previous = [json.loads(x) for x in args.out.read_text(encoding="utf-8").splitlines() if x.strip()]
    seen = {(r["seed"], r["opponent"], r["seat"], r["policy"]): r for r in previous}
    jobs = [(args.start + i, opponent, seat, policy)
            for i in range(args.seeds) for opponent in OPPONENTS
            for seat in (0, 1) for policy in ("baseline", "candidate")
            if (args.start + i, opponent, seat, policy) not in seen]
    with args.out.open("a", encoding="utf-8", buffering=1) as out:
        if args.workers > 1:
            with ProcessPoolExecutor(max_workers=min(args.workers, os.cpu_count() or 1)) as pool:
                results = pool.map(_play_job, jobs)
                for record in results:
                    key = record["seed"], record["opponent"], record["seat"], record["policy"]
                    out.write(json.dumps(record, separators=(",", ":")) + "\n")
                    out.flush()
                    seen[key] = record
                    if len(seen) % 20 == 0:
                        print(f"games={len(seen)}", flush=True)
        else:
            for job in jobs:
                record = _play_job(job)
                key = record["seed"], record["opponent"], record["seat"], record["policy"]
                out.write(json.dumps(record, separators=(",", ":")) + "\n")
                out.flush()
                seen[key] = record
                if len(seen) % 20 == 0:
                    print(f"games={len(seen)}", flush=True)
    rows = list(seen.values())
    for policy in ("baseline", "candidate"):
        subset = [r for r in rows if r["policy"] == policy]
        print(policy, "winscore", statistics.mean(r["win_score"] for r in subset),
              "median_margin", statistics.median(r["margin"] for r in subset),
              "errors", sum(r["errors"] for r in subset), flush=True)
    print("paired_95_lower", bootstrap_lower(rows, random.Random(20260922)), flush=True)


if __name__ == "__main__":
    main()
