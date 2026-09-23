"""Paired C++ bridge screen for small market-policy variants.

This uses the local C++ port for research; it is not an official Kaggle game.
Rows are append-only and keyed by seed, opponent, seat, and variant.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics

from economics_search import CANDIDATE, OPPONENTS, ROOT, load_agent
from cpp_bridge import CppGame

OPPONENTS.update({
    "farming_score_v2": ROOT / "other_people/farming_score_v2/main.py",
    "v47": ROOT / "other_people/v47/main.py",
    "v50": ROOT / "other_people/v50/main.py",
})


PASS = {"farmer": ["PASS"], "hands": [], "market": []}
VARIANTS = ("incumbent", "no_pump", "pump_80", "floor_10", "floor_20", "floor_25", "floor_40",
            "sub42", "sub42_early_30", "sub42_early_40", "sub42_early_50", "sub42_early_80",
            "sub42_early_100", "sub42_early_10_p1", "sub42_early_20_p1",
            "sub42_early_30_p1", "sub42_early_40_p1",
            "sub42_early_50_p1", "sub42_early_80_p1", "sub42_early_100_p1",
            "sub42_early_50_p12", "sub42_early_50_p1_projected", "sub43", "sub44",
            "sub44_no_pump", "sub44_pump80", "sub44_pump120",
            "sub44_earlypump72", "sub44_earlypump96", "sub44_earlypump120",
            "sub44_no_milk", "sub44_no_strawberry", "sub44_no_egg", "sub44_no_wool",
            "sub44_no_milk_egg",
            "sub44_milkmin80", "sub44_milkmin100", "sub44_milkmin120",
            "sub44_milkmin140", "sub44_milkmin160", "sub44_milkmin200",
            "sub44_backlog30", "sub44_backlog60", "sub44_backlog100", "sub44_backlog9999")


def candidate_path(variant: str) -> Path:
    if variant.startswith("sub44_milkmin"):
        price = variant.removeprefix("sub44_milkmin")
        return ROOT / f"submissions/submission_44/research/milk_min_{price}.py"
    if variant.startswith("sub44_backlog"):
        limit = variant.removeprefix("sub44_backlog")
        return ROOT / f"submissions/submission_44/research/pump_backlog_{limit}.py"
    if variant.startswith("sub44"):
        return ROOT / "submissions/submission_44/dist/main.py"
    if variant == "sub43":
        return ROOT / "submissions/submission_43/dist/main.py"
    if variant.startswith("sub42"):
        return ROOT / "submissions/submission_42/dist/main.py"
    return CANDIDATE


def play(seed: int, seat: int, opponent: str, variant: str):
    mine = load_agent(candidate_path(variant), f"screen_mine_{seed}_{seat}_{variant}")
    rival = load_agent(OPPONENTS[opponent], f"screen_rival_{seed}_{seat}_{variant}")
    if variant == "no_pump":
        mine._PUMP_FROM = 999
    elif variant == "pump_80":
        mine._PUMP_MAX = 80
    elif variant == "sub44_no_pump":
        mine._PUMP_FROM = 999
    elif variant == "sub44_pump80":
        mine._PUMP_MAX = 80
    elif variant == "sub44_pump120":
        mine._PUMP_MAX = 120
    elif variant.startswith("sub44_earlypump"):
        mine._PUMP_FROM = int(variant.removeprefix("sub44_earlypump"))
    elif variant.startswith("sub44_no_"):
        for item in variant.removeprefix("sub44_no_").upper().split("_"):
            mine._SUB44_EARLY_BASE.pop(item, None)
    elif variant.startswith("floor_"):
        floor = int(variant[-2:]) / 100
        mine._SALE_FLOOR_FRAC.update({item: floor for item in mine._EQ_ITEMS})
    def candidate_action(obs):
        action = mine.agent(obs)
        if not variant.startswith("sub42_early_") or not 24 <= obs["step"] < 700:
            return action
        phase = obs["step"] % 4
        p1_only = variant.endswith("_p1") or variant.endswith("_p1_projected")
        if phase == 0 or (p1_only and phase != 1) or (variant.endswith("_p12") and phase == 3):
            return action
        floor = int(variant.split("_")[2]) / 100
        orders = action.get("market", [])
        planned = {order[1] for order in orders if len(order) >= 3 and order[0] == "SELL"}
        shed = (mine.projected_shed(action, mine.FarmView(obs))
                if variant.endswith("_projected") else obs["private"]["shed"])
        prices = obs["market"]["prices"]
        base = {"CARROT": 35, "TOMATO": 60, "STRAWBERRY": 120, "MELON": 250,
                "EGG": 50, "MILK": 160, "WOOL": 200}
        for item, base_price in base.items():
            if len(orders) >= 10:
                break
            qty = int(shed.get(item, 0))
            if qty > 0 and item not in planned and prices[item] >= base_price * floor:
                orders.append(["SELL", item, qty])
        return action

    game = CppGame(seed)
    actions = [PASS, PASS]
    try:
        while not game.done():
            actions[seat] = candidate_action(game.observe(seat))
            actions[1 - seat] = rival.agent(game.observe(1 - seat))
            game.step(actions[0], actions[1])
        return game.money(seat), game.money(1 - seat), mine.agent.telemetry.get("mpc_errors", 0)
    finally:
        game.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=610000)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--opponents", nargs="+", default=["sub39", "v54", "pipe16"])
    parser.add_argument("--seats", nargs="+", type=int, default=[0, 1])
    parser.add_argument("--variants", nargs="+", default=list(VARIANTS))
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_40_r/margin_screen.jsonl")
    args = parser.parse_args()
    if any(v not in VARIANTS for v in args.variants):
        parser.error(f"variants must be from {VARIANTS}")
    if any(seat not in (0, 1) for seat in args.seats):
        parser.error("seats must be 0 or 1")
    rows = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line] if args.out.exists() else []
    seen = {(r["seed"], r["opponent"], r["seat"], r["variant"]) for r in rows}
    with args.out.open("a", encoding="utf-8", buffering=1) as output:
        for seed in range(args.start, args.start + args.seeds):
            for opponent in args.opponents:
                for seat in args.seats:
                    for variant in args.variants:
                        key = seed, opponent, seat, variant
                        if key in seen:
                            continue
                        mine, theirs, errors = play(seed, seat, opponent, variant)
                        row = dict(seed=seed, opponent=opponent, seat=seat, variant=variant,
                                   artifact_sha256=hashlib.sha256(candidate_path(variant).read_bytes()).hexdigest(),
                                   opponent_sha256=hashlib.sha256(OPPONENTS[opponent].read_bytes()).hexdigest(),
                                   mine=mine, theirs=theirs, margin=mine - theirs, errors=errors)
                        output.write(json.dumps(row, separators=(",", ":")) + "\n")
                        rows.append(row)
                        seen.add(key)
            print(f"seed={seed} games={len(rows)}", flush=True)
    for opponent in args.opponents:
        for variant in args.variants:
            selected = [r for r in rows if r["opponent"] == opponent and r["variant"] == variant
                        and r["seat"] in args.seats and args.start <= r["seed"] < args.start + args.seeds]
            if selected:
                print(opponent, variant, len(selected), "median", statistics.median(r["margin"] for r in selected),
                      "mean", round(statistics.mean(r["margin"] for r in selected)),
                      "errors", sum(r["errors"] for r in selected), flush=True)


if __name__ == "__main__":
    main()
