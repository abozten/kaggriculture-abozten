"""Fit a one-decision route policy keyed by the ordered first two shops."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = ROOT / "submissions/submission_44/dist/main.py"


def fit(rows, min_seeds=4, min_gain=10):
    grouped = defaultdict(list)
    for row in rows:
        assert row["source"] == 105 and row["target"] == 107
        assert row["mpc_errors"] == [0, 0]
        grouped[tuple(row["shops"])].append(row)
    policy, report = {}, []
    for shops, group in sorted(grouped.items()):
        by_seed, by_opp = defaultdict(list), defaultdict(list)
        for row in group:
            by_seed[row["seed"]].append(row["delta"])
            by_opp[row["opponent"]].append(row["delta"])
        seed_means = {seed: mean(values) for seed, values in by_seed.items()}
        opponent_means = {opponent: mean(values) for opponent, values in by_opp.items()}
        # Treat a negative paired cell as evidence against this route in the
        # context. Route gains are small enough that offsetting losses matter.
        eligible = (len(by_seed) >= min_seeds and len(by_opp) >= 3
                    and mean(seed_means.values()) >= min_gain
                    and all(value > 0 for value in seed_means.values())
                    and all(value > 0 for value in opponent_means.values())
                    and all(row["delta"] >= 0 for row in group))
        report.append({"shops": shops, "seeds": len(by_seed), "cells": len(group),
                       "mean_seed_gain": round(mean(seed_means.values()), 2),
                       "worst_cell": min(row["delta"] for row in group),
                       "opponent_means": {k: round(v, 2) for k, v in sorted(opponent_means.items())},
                       "eligible": eligible})
        if eligible:
            policy[shops] = 107
    return policy, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=HERE / "training_pairs.jsonl")
    ap.add_argument("--out", type=Path, default=HERE / "candidate.py")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line]
    policy, report = fit(rows)
    base = BASE.read_bytes()
    suffix = ("\n# Ordered-shop route bandit, trained on paired C++ bridge returns.\n"
              f"_RL_CONTEXT_POLICY = {policy!r}\n"
              "_RL_CONTEXT_PARENT_ROUTER = _IMPL.chassis.router\n"
              "def _rl_context_router(observation, step, state):\n"
              "    route = _RL_CONTEXT_PARENT_ROUTER(observation, step, state)\n"
              "    if step == 144 and route == 105:\n"
              "        shops = tuple(observation['town']['unlocked_shops'][:2])\n"
              "        target = _RL_CONTEXT_POLICY.get(shops)\n"
              "        if target is not None:\n"
              "            state['route'] = target\n"
              "            return target\n"
              "    return route\n"
              "_IMPL.chassis.router = _rl_context_router\n")
    args.out.write_bytes(base + suffix.encode("utf-8"))
    manifest = {"base_sha256": hashlib.sha256(base).hexdigest(),
                "training_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
                "candidate_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
                "policy": {" | ".join(k): v for k, v in policy.items()}, "contexts": report}
    (HERE / "fit_report.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
