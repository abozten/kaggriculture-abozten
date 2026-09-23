"""Screen a compatible day-six route replacement with live opponent reactions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[3]
BRIDGE_TOOLS = ROOT / "submissions/submission_40_r/tools"
sys.path.insert(0, str(BRIDGE_TOOLS))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

CANDIDATE = ROOT / "submissions/submission_44/dist/main.py"
OPPONENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "v54": ROOT / "other_people/v54/main.py",
}


def play(seed, opponent, source, target):
    mine = load_agent(CANDIDATE, f"route_mine_{seed}_{opponent}_{target}")
    rival = load_agent(OPPONENTS[opponent], f"route_rival_{seed}_{opponent}_{target}")
    chassis = mine._IMPL.chassis
    parent_router = chassis.router

    def router(observation, step, state):
        route = parent_router(observation, step, state)
        if 144 <= step < 648 and state.get("route") == source:
            state["route"] = target
            return target
        return route

    chassis.router = router
    game = CppGame(seed)
    try:
        while not game.done():
            game.step(mine.agent(game.observe(0)), rival.agent(game.observe(1)))
        return game.money(0) - game.money(1), mine.agent.telemetry.get("mpc_errors", 0)
    finally:
        game.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=int, required=True)
    parser.add_argument("--targets", type=int, nargs="+", required=True)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--opponents", nargs="+", default=["v54", "v50", "sub39"])
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_44/route_screen.jsonl")
    args = parser.parse_args()
    rows = [json.loads(x) for x in args.out.read_text(encoding="utf-8").splitlines() if x] if args.out.exists() else []
    seen = {(r["seed"], r["opponent"], r["source"], r["target"]) for r in rows}
    with args.out.open("a", encoding="utf-8", buffering=1) as output:
        for seed in args.seeds:
            for opponent in args.opponents:
                for target in args.targets:
                    key = seed, opponent, args.source, target
                    if key in seen:
                        continue
                    margin, errors = play(seed, opponent, args.source, target)
                    row = dict(seed=seed, opponent=opponent, source=args.source,
                               target=target, margin=margin, errors=errors)
                    output.write(json.dumps(row, separators=(",", ":")) + "\n")
                    rows.append(row)
                    seen.add(key)
            print(f"seed={seed} games={len(rows)}", flush=True)
    for opponent in args.opponents:
        for target in args.targets:
            subset = [r["margin"] for r in rows if r["seed"] in args.seeds and r["opponent"] == opponent
                      and r["source"] == args.source and r["target"] == target]
            print(opponent, target, "games", len(subset), "median", statistics.median(subset), flush=True)


if __name__ == "__main__":
    main()
