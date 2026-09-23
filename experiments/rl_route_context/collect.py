"""Collect paired Sub44 route returns, grouped by the ordered first two shops.

Uses the local C++ game bridge for training screens. Official-interpreter
games, on disjoint seeds, are still required before promotion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "submissions/submission_40_r/tools"))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

BASE = ROOT / "submissions/submission_44/dist/main.py"
OPPONENTS = {
    "v54": ROOT / "other_people/v54/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "sub39": ROOT / "submissions/submission_39/main.py",
    "sub44": BASE,
}


def play(seed: int, seat: int, opponent: str, target: int | None):
    mine = load_agent(BASE, f"mine_{seed}_{seat}_{opponent}_{target}")
    rival = load_agent(OPPONENTS[opponent], f"rival_{seed}_{seat}_{opponent}_{target}")
    parent_router = mine._IMPL.chassis.router
    seen = {}

    def router(obs, step, state):
        route = parent_router(obs, step, state)
        if step == 144:
            seen["source"] = route
            seen["shops"] = tuple(obs["town"]["unlocked_shops"][:2])
            if target is not None and route == 105:
                state["route"] = target
                return target
        return route

    mine._IMPL.chassis.router = router
    game = CppGame(seed)
    try:
        while not game.done():
            actions = [None, None]
            actions[seat] = mine.agent(game.observe(seat))
            actions[1 - seat] = rival.agent(game.observe(1 - seat))
            game.step(*actions)
        margin = game.money(seat) - game.money(1 - seat)
        errors = mine.agent.telemetry.get("mpc_errors", 0)
        return margin, seen, errors
    finally:
        game.close()


def select(scan: Path, min_context_seeds: int, seeds_per_context: int, max_contexts: int):
    by_shops = defaultdict(list)
    for line in scan.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["route"] == 105:
            by_shops[tuple(row["shops"])].append(row["seed"])
    eligible = [(shops, sorted(set(seeds))) for shops, seeds in by_shops.items()
                if len(set(seeds)) >= min_context_seeds]
    eligible.sort(key=lambda x: (-len(x[1]), x[0]))
    return [(shops, seeds[:seeds_per_context]) for shops, seeds in eligible[:max_contexts]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", type=Path, default=HERE / "train_routes.jsonl")
    ap.add_argument("--out", type=Path, default=HERE / "training_pairs.jsonl")
    ap.add_argument("--min-context-seeds", type=int, default=3)
    ap.add_argument("--seeds-per-context", type=int, default=4)
    ap.add_argument("--max-contexts", type=int, default=6)
    ap.add_argument("--opponents", nargs="+", choices=OPPONENTS, default=["v54", "v50", "sub39"])
    ap.add_argument("--seats", nargs="+", type=int, choices=(0, 1), default=[0])
    args = ap.parse_args()
    contexts = select(args.scan, args.min_context_seeds, args.seeds_per_context, args.max_contexts)
    print("contexts", contexts, flush=True)
    if not contexts:
        raise SystemExit("No shop pair has enough seeds")
    if args.out.exists():
        rows = [json.loads(x) for x in args.out.read_text(encoding="utf-8").splitlines() if x]
    else:
        rows = []
    existing = {(r["seed"], r["seat"], r["opponent"]) for r in rows}
    base_hash = hashlib.sha256(BASE.read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8", buffering=1) as f:
        for shops, seeds in contexts:
            for seed in seeds:
                for opponent in args.opponents:
                    for seat in args.seats:
                        key = seed, seat, opponent
                        if key in existing:
                            continue
                        baseline, before, errors0 = play(seed, seat, opponent, None)
                        candidate, after, errors1 = play(seed, seat, opponent, 107)
                        assert before == after, (key, before, after)
                        if before["source"] != 105:
                            print(f"skip {key}: source route {before['source']}", flush=True)
                            continue
                        row = {"seed": seed, "seat": seat, "opponent": opponent,
                               "shops": before["shops"], "source": 105, "target": 107,
                               "baseline_margin": baseline, "candidate_margin": candidate,
                               "delta": candidate - baseline, "mpc_errors": [errors0, errors1],
                               "base_sha256": base_hash}
                        f.write(json.dumps(row, separators=(", ", ":")) + "\n")
                        existing.add(key)
                print(f"shops={shops} seed={seed} pairs={len(existing)}", flush=True)


if __name__ == "__main__":
    main()
