"""Diagnostic: replay a recorded opponent's actions against live local agents.

This is an open-loop route probe, not a deployable agent or promotion test.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "submissions/submission_40_r/tools"))
from cpp_bridge import CppGame  # noqa: E402
from economics_search import load_agent  # noqa: E402

OPPONENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "v54": ROOT / "other_people/v54/main.py",
}
TAPE = ROOT / "kaggle_logs/_ltape_112014364/tape.json"
BASE = ROOT / "submissions/submission_44/dist/main.py"


def play(seed, opponent, use_tape):
    actions = json.loads(TAPE.read_text(encoding="utf-8")) if use_tape else None
    mine = None if use_tape else load_agent(BASE, f"gold_base_{seed}_{opponent}")
    rival = load_agent(OPPONENTS[opponent], f"gold_rival_{seed}_{opponent}_{use_tape}")
    game = CppGame(seed)
    try:
        while not game.done():
            obs = game.observe(0)
            action = actions[obs["step"]] if use_tape else mine.agent(obs)
            game.step(action, rival.agent(game.observe(1)))
        return game.money(0) - game.money(1), game.metrics(0)
    finally:
        game.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=615000)
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()
    for opponent in OPPONENTS:
        results = {"baseline": [], "tape": []}
        for seed in range(args.start, args.start + args.seeds):
            for name, use_tape in (("baseline", False), ("tape", True)):
                margin, metrics = play(seed, opponent, use_tape)
                results[name].append(margin)
                print(json.dumps(dict(seed=seed, opponent=opponent, policy=name,
                                      margin=margin, money=metrics["money"])), flush=True)
        print(opponent, {k: statistics.median(v) for k, v in results.items()}, flush=True)


if __name__ == "__main__":
    main()
