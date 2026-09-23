"""Compare candidate and rival production, sales, and spend in one live game."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "submissions/submission_40_r/tools"))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

AGENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "v54": ROOT / "other_people/v54/main.py",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--opponent", choices=tuple(AGENTS), default="sub39")
    args = parser.parse_args()
    mine = load_agent(ROOT / "submissions/submission_44/dist/main.py", "metrics_mine")
    rival = load_agent(AGENTS[args.opponent], "metrics_rival")
    game = CppGame(args.seed)
    try:
        while not game.done():
            game.step(mine.agent(game.observe(0)), rival.agent(game.observe(1)))
        left, right = game.metrics(0), game.metrics(1)
        result = dict(seed=args.seed, opponent=args.opponent,
                      margin=left["money"] - right["money"],
                      pump={key: mine._SUB40C_REPORT.get(key) for key in
                            ("pump_buys", "pump_units", "pump_skips", "unwind_sells", "unwind_units")},
                      rival_wheat_estimate={key: mine._MPC_STATES[0].get(key) for key in
                                            ("rival_buy_hat", "rival_sell_hat", "confidence")},
                      totals={key: [left[key], right[key]] for key in
                              ("money", "sell_revenue", "total_spend", "hire_spend", "land_spend",
                               "crop_losses", "escapes", "shed_total")},
                      items={key: {item: [left[key].get(item, 0), right[key].get(item, 0)]
                                   for item in left[key]} for key in
                             ("produced", "sold_units", "item_revenue", "item_spend")})
        print(json.dumps(result, indent=2), flush=True)
    finally:
        game.close()


if __name__ == "__main__":
    main()
