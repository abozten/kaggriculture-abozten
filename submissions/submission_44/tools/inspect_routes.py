"""Record the route selected at the day-six latch on live C++ bridge games."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
BRIDGE_TOOLS = ROOT / "submissions/submission_40_r/tools"
sys.path.insert(0, str(BRIDGE_TOOLS))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

AGENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "sub40": ROOT / "submissions/submission_40/dist/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "v54": ROOT / "other_people/v54/main.py",
}
CANDIDATE = ROOT / "submissions/submission_44/dist/main.py"


def inspect(seed, opponent):
    mine = load_agent(CANDIDATE, f"route_mine_{seed}_{opponent}")
    rival = load_agent(AGENTS[opponent], f"route_rival_{seed}_{opponent}")
    game = CppGame(seed)
    try:
        while game.observe(0)["step"] <= 144:
            left = game.observe(0)
            right = game.observe(1)
            game.step(mine.agent(left), rival.agent(right))
        route = mine._IMPL.chassis.players[0]["route"]
        obs = game.observe(0)
        return dict(seed=seed, opponent=opponent, shops=obs["town"]["unlocked_shops"][:2], route=route)
    finally:
        game.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=615000)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--opponent", choices=tuple(AGENTS), default="v54")
    args = parser.parse_args()
    for seed in range(args.start, args.start + args.seeds):
        print(json.dumps(inspect(seed, args.opponent), separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
