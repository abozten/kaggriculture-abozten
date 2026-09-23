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
SOURCE_ROUTE = 105
TARGET_ROUTE = 107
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
            town = obs.get("town", {}) if isinstance(obs, dict) else getattr(obs, "town", {})
            shops = town.get("unlocked_shops", []) if hasattr(town, "get") else getattr(town, "unlocked_shops", [])
            seen["shops"] = tuple((shops or [])[:2])
            if target is not None and route == SOURCE_ROUTE:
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
        if not line:
            continue
        row = json.loads(line)
        if row["route"] == SOURCE_ROUTE:
            by_shops[tuple(row["shops"])].append(row["seed"])
    eligible = [
        (shops, sorted(set(seeds)))
        for shops, seeds in by_shops.items()
        if len(set(seeds)) >= min_context_seeds
    ]
    eligible.sort(key=lambda x: (-len(x[1]), x[0]))
    return [(shops, seeds[:seeds_per_context]) for shops, seeds in eligible[:max_contexts]]


def _load_existing(path: Path, base_hash: str):
    if not path.exists():
        return []
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]
    stale = [i for i, row in enumerate(rows) if row.get("base_sha256") != base_hash]
    if stale:
        raise SystemExit(
            f"{path} contains {len(stale)} row(s) from a different or unknown base build; "
            "use a fresh --out file instead of mixing experiments"
        )
    return rows


def _cell_key(shops, seed, seat, opponent, target=TARGET_ROUTE):
    return tuple(shops), seed, seat, opponent, SOURCE_ROUTE, target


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

    base_hash = hashlib.sha256(BASE.read_bytes()).hexdigest()
    rows = _load_existing(args.out, base_hash)
    existing = {
        _cell_key(r["shops"], r["seed"], r["seat"], r["opponent"], r.get("target", TARGET_ROUTE))
        for r in rows
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8", buffering=1) as f:
        for shops, seeds in contexts:
            for seed in seeds:
                for opponent in args.opponents:
                    for seat in args.seats:
                        key = _cell_key(shops, seed, seat, opponent)
                        if key in existing:
                            continue

                        baseline, before, errors0 = play(seed, seat, opponent, None)
                        candidate, after, errors1 = play(seed, seat, opponent, TARGET_ROUTE)
                        if before != after:
                            raise RuntimeError(f"paired runs diverged before intervention for {key}: {before!r} != {after!r}")
                        if before.get("source") != SOURCE_ROUTE:
                            print(f"skip {key}: source route {before.get('source')}", flush=True)
                            continue
                        if tuple(before.get("shops", ())) != tuple(shops):
                            raise RuntimeError(
                                f"scan/runtime shop mismatch for {key}: selected {shops!r}, observed {before.get('shops')!r}"
                            )

                        row = {
                            "seed": seed,
                            "seat": seat,
                            "opponent": opponent,
                            "shops": before["shops"],
                            "source": SOURCE_ROUTE,
                            "target": TARGET_ROUTE,
                            "baseline_margin": baseline,
                            "candidate_margin": candidate,
                            "delta": candidate - baseline,
                            "mpc_errors": [errors0, errors1],
                            "base_sha256": base_hash,
                        }
                        f.write(json.dumps(row, separators=(", ", ":")) + "\n")
                        existing.add(key)
                print(f"shops={shops} seed={seed} pairs={len(existing)}", flush=True)


if __name__ == "__main__":
    main()
