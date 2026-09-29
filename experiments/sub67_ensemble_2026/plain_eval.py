"""Targeted paired check using Kaggriculture's unmodified random stream.

Run only candidates that pass the disjoint controlled-RNG holdout. This uses
the official interpreter through gauntlet_fast, with no weed-RNG patch.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import time

import paired_eval as paired
import numpy as np


HERE = Path(__file__).resolve().parent
OUT = HERE / "plain_run"
SEEDS = [910000001 + 1009 * i for i in range(12)]
OPPONENTS = ("s67_v2f", "s67_v3f")


def jobs_for(candidates):
    jobs, seen = [], set()
    for policy in (paired.BASELINE, *candidates):
        for opponent in OPPONENTS:
            for seed in SEEDS:
                for job in ((policy, opponent, seed), (opponent, policy, seed)):
                    if job not in seen:
                        seen.add(job)
                        jobs.append(job)
    return jobs


def selected_candidates():
    report = json.loads((paired.OUT / "holdout_summary.json").read_text(encoding="utf-8"))
    return [name for name, row in report["candidates"].items()
            if row["mean_delta"] > 0 and row["win_delta"] >= 0]


def run(jobs, procs):
    import gauntlet_fast as GF

    path = OUT / "games.jsonl"
    OUT.mkdir(exist_ok=True)
    done = set()
    if path.exists():
        rows, _ = paired.read_rows(path)
        done = set(rows)
    pending = [job for job in jobs if job not in done]
    print(f"unmodified RNG: {len(jobs)} requested, {len(pending)} pending", flush=True)
    if not pending:
        return
    t0 = time.monotonic()
    errors = 0
    with ProcessPoolExecutor(max_workers=procs, initializer=paired.register) as pool, \
            path.open("a", encoding="utf-8", buffering=1) as output:
        futures = [pool.submit(GF.play, job) for job in pending]
        for n, future in enumerate(as_completed(futures), 1):
            row = future.result()
            errors += "error" in row
            output.write(json.dumps(row) + "\n")
            if n == 1 or n % 10 == 0 or n == len(pending):
                rate = n / max(time.monotonic() - t0, 0.001)
                print(f"unmodified RNG: {n}/{len(pending)} errors={errors} "
                      f"{rate * 60:.1f}/min ETA={(len(pending)-n)/rate/60:.1f}min", flush=True)


def score(candidates, expected):
    rows, errors = paired.read_rows(OUT / "games.jsonl")
    missing = [job for job in expected if job not in rows]
    if errors or missing:
        raise RuntimeError(f"{len(errors)} game errors; {len(missing)} missing jobs")
    report = {"status": "local check, not promoted", "rng": "unmodified",
              "seed_count": len(SEEDS), "opponents": list(OPPONENTS),
              "games": len(expected), "errors": 0, "candidates": {}}
    for candidate in candidates:
        pairs, by_opp = [], {}
        for opponent in OPPONENTS:
            sub = []
            for seed in SEEDS:
                for seat in (0, 1):
                    cm = paired.policy_margin(rows, candidate, opponent, seed, seat)
                    bm = paired.policy_margin(rows, paired.BASELINE, opponent, seed, seat)
                    sub.append({"seed": seed, "delta": cm - bm,
                                "win_delta": paired.win(cm) - paired.win(bm)})
            pairs.extend(sub)
            by_opp[opponent] = {"mean_delta": float(np.mean([x["delta"] for x in sub])),
                                "win_delta": float(np.mean([x["win_delta"] for x in sub]))}
        seed_means = np.array([np.mean([x["delta"] for x in pairs if x["seed"] == seed])
                               for seed in SEEDS])
        rng = np.random.default_rng(260929)
        boot = np.mean(rng.choice(seed_means, size=(4000, len(SEEDS)), replace=True), axis=1)
        report["candidates"][candidate] = {
            "n": len(pairs), "mean_delta": float(np.mean(seed_means)),
            "seed_bootstrap_95": [float(x) for x in np.quantile(boot, [0.025, 0.975])],
            "win_delta": float(np.mean([x["win_delta"] for x in pairs])),
            "by_opponent": by_opp}
    (OUT / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=6)
    args = ap.parse_args()
    if args.procs < 1:
        ap.error("procs must be positive")
    paired.register()
    paired.check_seed_disjoint()
    if set(SEEDS) & set(paired.seeds("dev") + paired.seeds("holdout")):
        raise RuntimeError("plain-check seeds overlap controlled screens")
    index = paired.S67 / "data2" / "index.jsonl"
    archived = {json.loads(line)["seed"] for line in index.open(encoding="utf-8") if line.strip()}
    if set(SEEDS) & archived:
        raise RuntimeError("plain-check seeds overlap archived BC games")
    candidates = selected_candidates()
    if not candidates:
        print("No candidate passed holdout; unmodified-RNG check skipped", flush=True)
        return
    jobs = jobs_for(candidates)
    run(jobs, args.procs)
    score(candidates, jobs)


if __name__ == "__main__":
    main()
