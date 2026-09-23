"""Show public money and market actions around the opening hire boundary."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "submissions/submission_40_r/tools"))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

CANDIDATE = ROOT / "submissions/submission_44/dist/main.py"
OPPONENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v54": ROOT / "other_people/v54/main.py",
    "v50": ROOT / "other_people/v50/main.py",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--opponent", choices=tuple(OPPONENTS), default="sub39")
    args = parser.parse_args()
    mine = load_agent(CANDIDATE, "opening_mine")
    rival = load_agent(OPPONENTS[args.opponent], "opening_rival")
    game = CppGame(args.seed)
    try:
        while game.observe(0)["step"] < 29:
            left = game.observe(0)
            right = game.observe(1)
            step = left["step"]
            left_action = mine.agent(left)
            right_action = rival.agent(right)
            if step in (0, 1, 2, 3, 22, 23, 24, 25, 26, 27, 28):
                record = dict(step=step,
                              mine_money=left["farms"][0]["money"],
                              rival_money=left["farms"][1]["money"],
                              mine_hands=len(left["farms"][0]["hands"]),
                              rival_hands=len(left["farms"][1]["hands"]),
                              mine_market=left_action["market"], rival_market=right_action["market"])
                print(json.dumps(record, separators=(",", ":")), flush=True)
            game.step(left_action, right_action)
    finally:
        game.close()


if __name__ == "__main__":
    main()
