"""Extract event-boundary effects from exact Kaggriculture replay continuations.

Run from the repository root. The control seat passes and places no market orders
for the segment; the rival keeps its recorded actions. Each segment ends no later
than the current day, so the control cannot change a later shop draw.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import random
from collections import Counter
from pathlib import Path

PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
CROPS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON")
ANIMALS = ("GOOSE", "COW", "SHEEP")


def features(row, seat):
    obs = row[seat]["observation"]
    own, rival = obs["farms"][seat], obs["farms"][1 - seat]
    private = obs["private"]
    tiles = [tile for line in own["tiles"] for tile in line if isinstance(tile, dict)]
    crops = Counter(tile.get("crop") for tile in tiles if tile.get("kind") == "PLANT")
    animals = Counter(tile.get("animal") for tile in tiles if tile.get("animal"))
    shed = private["shed"]
    market = obs["market"]["inventory"]
    values = [float(own["money"]), float(rival["money"])]
    values += [float(crops[name]) for name in CROPS]
    values += [float(animals[name]) for name in ANIMALS]
    values += [float(shed.get(name, 0)) for name in PRODUCTS]
    values += [float(market.get(name, 0)) for name in PRODUCTS]
    return values


FEATURE_NAMES = (["own_cash", "rival_cash"] + [f"crop_{x}" for x in CROPS]
                 + [f"animal_{x}" for x in ANIMALS] + [f"shed_{x}" for x in PRODUCTS]
                 + [f"market_{x}" for x in PRODUCTS])


def action_event(action):
    orders = action.get("market", []) or []
    op_counts = Counter(a[0] for a in [action.get("farmer", []), *(action.get("hands", []) or [])] if a)
    if any(o and o[0] == "BUY_LAND" for o in orders):
        return "land"
    if any(o and o[0] == "BUY_ANIMAL" for o in orders):
        return "animal"
    if op_counts["HARVEST"] >= 3:
        return "harvest"
    if sum(int(o[2]) for o in orders if len(o) >= 3 and o[0] == "SELL") >= 12:
        return "liquidation"
    return ""


def segments(rows, seat):
    start = 0
    for end in range(1, len(rows)):
        action = rows[end][seat].get("action") or {}
        reason = action_event(action)
        if end % 24 == 0:
            reason = "day"
        if end - start >= 24:
            reason = "limit"
        if reason and (end - start >= 4 or reason == "day"):
            yield start, end, reason
            start = end


def counterfactual(replay, seat, start, end):
    from kaggle_environments import make
    from kaggle_environments.utils import structify

    rows = replay["steps"]
    seed = replay["info"]["seed"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        configuration = dict(replay.get("configuration", {}))
        configuration["seed"] = seed
        env = make("kaggriculture", configuration=configuration, debug=False)
        env.reset()
        env.state = structify(rows[start])
        env.steps = [None] * start + [env.state]
        for step in range(start + 1, end + 1):
            rival_action = rows[step][1 - seat].get("action") or {}
            actions = [{"farmer": ["PASS"], "hands": [], "market": []}, rival_action]
            if seat == 1:
                actions.reverse()
            env.step(actions)
    # Features expects replay-shaped rows and both private observations.
    return features([dict(observation=s.observation) for s in env.state], seat)


def extract(path, max_segments=80):
    replay = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = replay["steps"]
    names = replay["info"]["TeamNames"]
    seats = [i for i, name in enumerate(names) if "DSM" in name.upper()]
    if len(seats) != 1:
        raise ValueError(f"Expected exactly one DSM seat in {path}: {names}")
    seat = seats[0]
    all_segments = list(segments(rows, seat))
    if max_segments and len(all_segments) > max_segments:
        sampled = set(random.Random(replay["info"]["seed"]).sample(range(len(all_segments)), max_segments))
        all_segments = [seg for i, seg in enumerate(all_segments) if i in sampled]
    result = []
    for start, end, reason in all_segments:
        base = features(rows[start], seat)
        factual = features(rows[end], seat)
        control = counterfactual(replay, seat, start, end)
        result.append(dict(ep=replay["info"]["EpisodeId"], seed=replay["info"]["seed"],
                           seat=seat, start=start, end=end, reason=reason,
                           context=base,
                           raw=[b - a for a, b in zip(base, factual)],
                           causal=[b - a for a, b in zip(control, factual)]))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-segments", type=int, default=80)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as fh:
        for path in args.paths:
            rows = extract(path, args.max_segments)
            for row in rows:
                fh.write(json.dumps(row) + "\n")
            fh.flush()
            print(path.name, len(rows), flush=True)


if __name__ == "__main__":
    main()
