"""Fit a one-decision route policy keyed by the ordered first two shops."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = ROOT / "submissions/submission_44/dist/main.py"
SOURCE_ROUTE = 105
TARGET_ROUTE = 107


def _validate_rows(rows):
    """Fail closed on malformed or duplicated paired-return cells."""
    seen_cells = set()
    for i, row in enumerate(rows):
        if row.get("source") != SOURCE_ROUTE or row.get("target") != TARGET_ROUTE:
            raise ValueError(
                f"row {i}: expected source/target {SOURCE_ROUTE}->{TARGET_ROUTE}, "
                f"got {row.get('source')}->{row.get('target')}"
            )
        if row.get("mpc_errors") != [0, 0]:
            raise ValueError(f"row {i}: non-zero MPC errors: {row.get('mpc_errors')!r}")

        shops = row.get("shops")
        if not isinstance(shops, (list, tuple)) or len(shops) != 2 or not all(isinstance(x, str) for x in shops):
            raise ValueError(f"row {i}: shops must be an ordered pair of strings")
        if "seed" not in row or "opponent" not in row:
            raise ValueError(f"row {i}: missing seed/opponent")
        try:
            delta = float(row["delta"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"row {i}: invalid delta {row.get('delta')!r}") from exc
        if not math.isfinite(delta):
            raise ValueError(f"row {i}: non-finite delta {row['delta']!r}")

        # seat is optional for older/synthetic unit-test rows.  Within a real
        # collected dataset it distinguishes the two paired game orientations.
        cell = (tuple(shops), row["seed"], row.get("seat"), row["opponent"])
        if cell in seen_cells:
            raise ValueError(f"row {i}: duplicate experimental cell {cell!r}")
        seen_cells.add(cell)


def _require_matching_base(rows, expected_sha256):
    """Prevent fitting a candidate from measurements made on another base build."""
    mismatches = []
    for i, row in enumerate(rows):
        got = row.get("base_sha256")
        if got != expected_sha256:
            mismatches.append((i, got))
    if mismatches:
        preview = ", ".join(f"row {i}={sha or '<missing>'}" for i, sha in mismatches[:3])
        more = " ..." if len(mismatches) > 3 else ""
        raise ValueError(
            f"training data was not collected from the current base ({expected_sha256}); "
            f"mismatches: {preview}{more}"
        )


def fit(rows, min_seeds=4, min_gain=10, min_opponents=3):
    if min_seeds < 1:
        raise ValueError("min_seeds must be >= 1")
    if min_opponents < 1:
        raise ValueError("min_opponents must be >= 1")

    rows = list(rows)
    _validate_rows(rows)

    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row["shops"])].append(row)

    policy, report = {}, []
    for shops, group in sorted(grouped.items()):
        by_seed, by_opp = defaultdict(list), defaultdict(list)
        cells_by_seed = defaultdict(set)
        expected_cells = set()
        for row in group:
            delta = float(row["delta"])
            by_seed[row["seed"]].append(delta)
            by_opp[row["opponent"]].append(delta)
            cell = (row["opponent"], row.get("seat"))
            cells_by_seed[row["seed"]].add(cell)
            expected_cells.add(cell)

        seed_means = {seed: mean(values) for seed, values in by_seed.items()}
        opponent_means = {opponent: mean(values) for opponent, values in by_opp.items()}
        complete_design = all(cells == expected_cells for cells in cells_by_seed.values())

        # Fail closed: a context is promoted only when the paired design is
        # complete and there is no adverse individual cell, seed, or opponent.
        eligible = (
            len(by_seed) >= min_seeds
            and len(by_opp) >= min_opponents
            and complete_design
            and mean(seed_means.values()) >= min_gain
            and all(value > 0 for value in seed_means.values())
            and all(value > 0 for value in opponent_means.values())
            and all(float(row["delta"]) >= 0 for row in group)
        )
        report.append(
            {
                "shops": shops,
                "seeds": len(by_seed),
                "cells": len(group),
                "complete_design": complete_design,
                "mean_seed_gain": round(mean(seed_means.values()), 2),
                "worst_cell": min(float(row["delta"]) for row in group),
                "opponent_means": {k: round(v, 2) for k, v in sorted(opponent_means.items())},
                "eligible": eligible,
            }
        )
        if eligible:
            policy[shops] = TARGET_ROUTE
    return policy, report


def _router_suffix(policy):
    return (
        "\n# Ordered-shop route bandit, trained on paired C++ bridge returns.\n"
        f"_RL_CONTEXT_POLICY = {policy!r}\n"
        "_RL_CONTEXT_PARENT_ROUTER = _IMPL.chassis.router\n"
        "def _rl_context_router(observation, step, state):\n"
        "    route = _RL_CONTEXT_PARENT_ROUTER(observation, step, state)\n"
        f"    if step == 144 and route == {SOURCE_ROUTE}:\n"
        "        town = _get(observation, 'town', {}) or {}\n"
        "        shops = tuple((_get(town, 'unlocked_shops', []) or [])[:2])\n"
        "        target = _RL_CONTEXT_POLICY.get(shops)\n"
        "        if target is not None:\n"
        "            state['route'] = target\n"
        "            return target\n"
        "    return route\n"
        "_IMPL.chassis.router = _rl_context_router\n"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=HERE / "training_pairs.jsonl")
    ap.add_argument("--out", type=Path, default=HERE / "candidate.py")
    ap.add_argument("--min-seeds", type=int, default=4)
    ap.add_argument("--min-gain", type=float, default=10)
    ap.add_argument("--min-opponents", type=int, default=3)
    args = ap.parse_args()

    rows = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line]
    base = BASE.read_bytes()
    base_sha256 = hashlib.sha256(base).hexdigest()
    _require_matching_base(rows, base_sha256)
    policy, report = fit(
        rows,
        min_seeds=args.min_seeds,
        min_gain=args.min_gain,
        min_opponents=args.min_opponents,
    )

    args.out.write_bytes(base + _router_suffix(policy).encode("utf-8"))
    manifest = {
        "base_sha256": base_sha256,
        "training_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "candidate_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
        "policy": {" | ".join(k): v for k, v in policy.items()},
        "contexts": report,
    }
    (HERE / "fit_report.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
