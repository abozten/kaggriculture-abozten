"""Fit a conservative day-six route bandit from paired live-game returns.

The source data are C++ bridge screens, so the result is only a research
candidate until it passes fresh games in the installed Python interpreter.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "submissions/submission_44/dist/main.py"
DATA = ROOT / "submissions/submission_44/route_screen.jsonl"
HERE = Path(__file__).resolve().parent


def fit(rows, min_seeds=5, min_gain=10):
    values = {(r["seed"], r["opponent"], r["source"], r["target"]): r["margin"] for r in rows}
    sources = sorted({r["source"] for r in rows})
    policy, report = {}, []
    for source in sources:
        arms = sorted({r["target"] for r in rows if r["source"] == source and r["target"] != source})
        ranked = []
        for target in arms:
            by_seed = defaultdict(list)
            for seed, opponent, src, arm in values:
                if src == source and arm == target and (seed, opponent, source, source) in values:
                    by_seed[seed].append(values[seed, opponent, source, target] - values[seed, opponent, source, source])
            seed_means = [mean(v) for v in by_seed.values()]
            eligible = len(seed_means) >= min_seeds and min(seed_means) > 0 and mean(seed_means) >= min_gain
            report.append(dict(source=source, target=target, seeds=len(seed_means),
                               mean_gain=round(mean(seed_means), 3) if seed_means else None,
                               worst_seed=round(min(seed_means), 3) if seed_means else None,
                               eligible=eligible))
            if eligible:
                ranked.append((mean(seed_means), target))
        if ranked:
            policy[source] = max(ranked)[1]
    return policy, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--out", type=Path, default=HERE / "candidate.py")
    args = ap.parse_args()
    rows = [json.loads(x) for x in args.data.read_text(encoding="utf-8").splitlines() if x]
    policy, report = fit(rows)
    if not policy:
        raise SystemExit("No eligible route switch")
    base = BASE.read_bytes()
    suffix = ("\n# Learned day-six route choice; source and parent policy stay frozen.\n"
              f"_RL_ROUTE_POLICY = {policy!r}\n"
              "_RL_PARENT_ROUTER = _IMPL.chassis.router\n"
              "def _rl_route_router(observation, step, state):\n"
              "    route = _RL_PARENT_ROUTER(observation, step, state)\n"
              "    if step == 144 and route in _RL_ROUTE_POLICY:\n"
              "        state['route'] = _RL_ROUTE_POLICY[route]\n"
              "        return state['route']\n"
              "    return route\n"
              "_IMPL.chassis.router = _rl_route_router\n")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(base + suffix.encode("utf-8"))
    manifest = {"base_sha256": hashlib.sha256(base).hexdigest(),
                "data_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
                "candidate_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
                "policy": policy, "arms": report}
    (args.out.parent / "training.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
