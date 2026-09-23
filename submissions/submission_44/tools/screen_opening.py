"""Screen alternate turn-zero wheat wash volumes with the same five-wheat net stock."""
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

CANDIDATE = ROOT / "submissions/submission_44/dist/main.py"
OPPONENTS = {
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v50": ROOT / "other_people/v50/main.py",
    "v54": ROOT / "other_people/v54/main.py",
}


def play(seed, opponent, volume, full):
    mine = load_agent(CANDIDATE, f"wash_mine_{seed}_{opponent}_{volume}")
    rival = load_agent(OPPONENTS[opponent], f"wash_rival_{seed}_{opponent}_{volume}")
    game = CppGame(seed)
    try:
        while not game.done():
            left = game.observe(0)
            right = game.observe(1)
            action = mine.agent(left)
            if left["step"] == 0 and volume != 20:
                action["market"][0][2] = volume
                action["market"][1][2] = volume - 5
            game.step(action, rival.agent(right))
            if not full:
                break
        final = game.observe(0)
        return dict(margin=game.money(0) - game.money(1),
                    mine=game.money(0), rival=game.money(1),
                    wheat=final["private"]["shed"].get("WHEAT", 0),
                    market_wheat=final["market"]["inventory"]["WHEAT"])
    finally:
        game.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[615000])
    parser.add_argument("--opponents", nargs="+", default=["sub39"])
    parser.add_argument("--volumes", type=int, nargs="+", default=[5, 10, 15, 20, 25, 30, 40, 60, 80])
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_44/opening_screen.jsonl")
    args = parser.parse_args()
    rows = [json.loads(x) for x in args.out.read_text(encoding="utf-8").splitlines() if x] if args.out.exists() else []
    seen = {(r["seed"], r["opponent"], r["volume"], r["full"]) for r in rows}
    with args.out.open("a", encoding="utf-8", buffering=1) as output:
        for seed in args.seeds:
            for opponent in args.opponents:
                for volume in args.volumes:
                    key = seed, opponent, volume, args.full
                    if key in seen:
                        continue
                    row = dict(seed=seed, opponent=opponent, volume=volume, full=args.full,
                               **play(seed, opponent, volume, args.full))
                    output.write(json.dumps(row, separators=(",", ":")) + "\n")
                    rows.append(row)
            print(f"seed={seed} games={len(rows)}", flush=True)
    for opponent in args.opponents:
        for volume in args.volumes:
            subset = [r["margin"] for r in rows if r["seed"] in args.seeds and r["opponent"] == opponent
                      and r["volume"] == volume and r["full"] == args.full]
            print(opponent, volume, "games", len(subset), "median", statistics.median(subset), flush=True)


if __name__ == "__main__":
    main()
