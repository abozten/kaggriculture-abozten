"""Production and spending diagnosis for one paired C++ game."""
from __future__ import annotations
import argparse
import json
from economics_search import BASELINE, CANDIDATE, load_agent
from cpp_bridge import CppGame

PASS = {"farmer": ["PASS"], "hands": [], "market": []}


def run(seed, candidate):
    module = load_agent(CANDIDATE if candidate else BASELINE,
                        "profile_candidate" if candidate else "profile_baseline")
    game = CppGame(seed)
    counts = {}
    try:
        while not game.done():
            action = module.candidate_agent(game.observe(0)) if candidate else module.agent(game.observe(0))
            for command in [action["farmer"], *action["hands"]]:
                counts[command[0]] = counts.get(command[0], 0) + 1
            game.step(action, PASS)
        result = game.metrics(0)
        result["actions"] = counts
        return result
    finally:
        game.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--seed", type=int, default=1000)
    args = parser.parse_args()
    print(json.dumps({"baseline": run(args.seed, False), "season_candidate": run(args.seed, True)}, indent=2))
