"""Resumable whole-season candidate search on the exact local C++ game engine.

The C++ engine handles every game transition. Both players see C++ observations
and execute their real Python policies; this also permits live opponent reactions.
The campaign cap counts every full game, including validation and holdout.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import random
import statistics
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from cpp_bridge import CppGame  # noqa: E402

BASELINE = ROOT / "submissions/submission_40/dist/main.py"
CANDIDATE = ROOT / "submissions/submission_40_r/dist/main.py"
ARTIFACT_SHA = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
OPPONENTS = {
    "sub40": BASELINE,
    "sub39": ROOT / "submissions/submission_39/main.py",
    "v54": ROOT / "other_people/v54/main.py",
    "pipe16": ROOT / "other_people/pipe16/main.py",
    "ahmetberat": ROOT / "other_people/ahmetberat/main.py",
}
PASS = {"farmer": ["PASS"], "hands": [], "market": []}
PHASES = 5


def load_agent(path, tag):
    spec = importlib.util.spec_from_file_location(tag, path)
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec.loader.exec_module(module)
    return module


def signature(plan):
    body = ARTIFACT_SHA.encode() + json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(body).hexdigest()[:16]


def mutate(parent, rng):
    plan = copy.deepcopy(parent)
    field = rng.choice(("crop_weights", "crop_weights", "crop_weights", "animals", "hands", "land", "cargo_threshold", "sale_delay", "opening_wash", "care", "fertilize"))
    if field in ("crop_weights", "animals"):
        rows = [list(x) for x in plan[field]]
        p = rng.randrange(PHASES)
        i = rng.randrange(len(rows[p]))
        rows[p][i] = max(0, min(10 if field == "crop_weights" else 4, rows[p][i] + rng.choice((-2, -1, 1, 2))))
        plan[field] = tuple(tuple(x) for x in rows)
    elif field in ("hands", "land"):
        rows = list(plan[field]); p = rng.randrange(PHASES)
        rows[p] = max(1 if field == "land" else 0, min(4 if field == "land" else 8, rows[p] + rng.choice((-1, 1))))
        plan[field] = tuple(rows)
    elif field in ("care", "fertilize"):
        rows = list(plan[field]); p = rng.randrange(PHASES)
        rows[p] = 1 - int(bool(rows[p]))
        plan[field] = tuple(rows)
    elif field == "cargo_threshold":
        plan[field] = max(2, min(12, plan[field] + rng.choice((-2, -1, 1, 2))))
    else:
        plan[field] = 1 - int(bool(plan[field]))
    return plan


def play(seed, seat, opponent, plan, contender, mode="season"):
    game = CppGame(seed)
    candidate = load_agent(CANDIDATE if contender else BASELINE, f"candidate_{seed}_{seat}")
    if contender and mode == "economic_floor":
        candidate._SALE_FLOOR_FRAC.clear()
    rival = load_agent(OPPONENTS[opponent], f"rival_{opponent}_{seed}_{seat}")
    candidate_fn = ((lambda o: candidate.candidate_agent(o, plan=plan))
                    if contender and mode == "season" else candidate.agent)
    actions = [PASS, PASS]
    errors = 0
    try:
        while not game.done():
            mine = game.observe(seat)
            theirs = game.observe(1 - seat)
            actions[seat] = candidate_fn(mine)
            actions[1 - seat] = rival.agent(theirs)
            if not isinstance(actions[seat], dict) or not isinstance(actions[1 - seat], dict):
                errors += 1
                break
            game.step(actions[0], actions[1])
        return game.money(seat), game.money(1 - seat), errors, game.metrics(seat)
    finally:
        game.close()


def run_one(record, out, seen):
    key = (record["artifact_sha"], record["stage"], record["policy"], record["seed"], record["seat"], record["opponent"])
    if key in seen:
        return None
    mine, theirs, errors, metrics = play(record["seed"], record["seat"], record["opponent"],
                                         record["plan"], record["contender"], record.get("mode", "season"))
    record.update(mine=mine, theirs=theirs, margin=mine - theirs,
                  win_score=1.0 if mine > theirs else 0.5 if mine == theirs else 0.0,
                  errors=errors, metrics=metrics)
    out.write(json.dumps(record, separators=(",", ":")) + "\n")
    out.flush()
    seen[key] = record
    return record


def bootstrap_lower(records, rng, replicates=2000):
    by_seed = {}
    for row in records:
        key = (row["seed"], row["opponent"], row["seat"])
        by_seed.setdefault(row["seed"], {}).setdefault((row["opponent"], row["seat"]), {})[row["policy"]] = row["win_score"]
    groups = []
    for values in by_seed.values():
        differences = [v["candidate"] - v["baseline"] for v in values.values() if "candidate" in v and "baseline" in v]
        if differences:
            groups.append(statistics.mean(differences))
    if not groups:
        return None
    draws = sorted(statistics.mean(rng.choices(groups, k=len(groups))) for _ in range(replicates))
    return draws[int(0.025 * (replicates - 1))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("search", "validation", "holdout"), default="search")
    parser.add_argument("--max-games", type=int, default=25000)
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--out", type=Path, default=ROOT / "submissions/submission_40_r/search_results.jsonl")
    args = parser.parse_args()
    if not 1 <= args.max_games <= 25000:
        parser.error("--max-games must be in 1..25000")
    existing = []
    if args.out.exists():
        existing = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()]
    seen = {(r.get("artifact_sha"), r["stage"], r["policy"], r["seed"], r["seat"], r["opponent"]): r for r in existing}
    if len(existing) >= args.max_games:
        print("game cap reached", flush=True); return
    model = load_agent(CANDIDATE, "search_plan")
    base = copy.deepcopy(model._DEFAULT_PLAN_NEW)
    rng = random.Random(20260922)
    plans = [(signature(base), base)]
    archetypes = (
        {"crop_weights": ((0, 2, 0, 0, 8),) * 2 + ((0, 8, 0, 0, 0),) * 3, "animals": ((0, 0, 0),) * 5},
        {"crop_weights": ((0, 2, 0, 0, 2),) * 5, "animals": ((2, 2, 2),) * 5},
        {"crop_weights": ((0, 5, 0, 3, 2),) * 2 + ((0, 5, 2, 3, 0),) * 3, "animals": ((2, 1, 1),) * 5},
    )
    for arm in archetypes:
        p = copy.deepcopy(base); p.update(arm); plans.append((signature(p), p))
    for _ in range(8):
        p = mutate(rng.choice(plans)[1], rng); plans.append((signature(p), p))
    opponents = tuple(OPPONENTS)
    seed_start = {"search": 100000, "validation": 200000, "holdout": 300000}[args.stage]
    last_log = time.monotonic()
    with args.out.open("a", encoding="utf-8", buffering=1) as out:
        if args.stage == "search":
            for round_idx in range(20):
                scored = []
                for policy, plan in plans:
                    results = []
                    for i in range(args.seeds):
                        for seat in (0, 1):
                            opponent = opponents[(round_idx + i) % len(opponents)]
                            record = dict(artifact_sha=ARTIFACT_SHA, stage="search", policy=policy, plan=plan, contender=True,
                                          seed=seed_start + round_idx * 100 + i, seat=seat, opponent=opponent)
                            row = run_one(record, out, seen)
                            if row is None: row = seen[(ARTIFACT_SHA, record["stage"], policy, record["seed"], seat, opponent)]
                            results.append(row)
                            if len(seen) >= args.max_games:
                                print("game cap reached", flush=True); return
                    score = (statistics.mean(r["win_score"] for r in results),
                             statistics.median(r["margin"] for r in results))
                    scored.append((score, policy, plan))
                    if time.monotonic() - last_log >= 30:
                        print(f"round={round_idx} evaluated={len(seen)} best={max(scored)[0]}", flush=True)
                        last_log = time.monotonic()
                scored.sort(reverse=True)
                print(f"round={round_idx} best={scored[0][0]} policy={scored[0][1]}", flush=True)
                if round_idx == 0 and scored[0][0][0] == 0.0 and scored[0][0][1] < -50000:
                    print("stop: all seeded farm schedules lost their live baseline games by over 50,000 coins; no finalist qualifies", flush=True)
                    return
                elite = [entry[2] for entry in scored[:3]]
                plans = [(signature(p), p) for p in elite]
                while len(plans) < 12:
                    p = mutate(rng.choice(elite), rng)
                    if signature(p) not in {x[0] for x in plans}: plans.append((signature(p), p))
        else:
            ranking_stage = "validation" if args.stage == "holdout" and any(r["stage"] == "validation" and r.get("artifact_sha") == ARTIFACT_SHA for r in existing) else "search"
            search_rows = [r for r in existing if r["stage"] == ranking_stage and r["policy"] != "baseline" and r.get("artifact_sha") == ARTIFACT_SHA]
            by_policy = {}
            for r in search_rows: by_policy.setdefault(r["policy"], []).append(r)
            ranked = sorted(by_policy, key=lambda k: (statistics.mean(r["win_score"] for r in by_policy[k]),
                                                     statistics.median(r["margin"] for r in by_policy[k])), reverse=True)
            if ranking_stage == "search" and ranked:
                best_rows = by_policy[ranked[0]]
                if max(r["win_score"] for r in best_rows) == 0.0 and statistics.median(r["margin"] for r in best_rows) < -50000:
                    print("no finalist: the best searched schedule remains over 50,000 coins behind with zero wins", flush=True)
                    return
            top = [by_policy[k][0]["plan"] for k in ranked[:3]] or [base]
            contenders = [(f"candidate_{i}", p) for i, p in enumerate(top)]
            if args.stage == "holdout": contenders = [("candidate", top[0])]
            contenders.append(("baseline", base))
            for i in range(args.seeds):
                for opponent in opponents:
                    for seat in (0, 1):
                        for policy, plan in contenders:
                            record = dict(artifact_sha=ARTIFACT_SHA, stage=args.stage, policy=policy, plan=plan,
                                          contender=policy != "baseline", seed=seed_start + i,
                                          seat=seat, opponent=opponent)
                            run_one(record, out, seen)
                            if len(seen) >= args.max_games:
                                print("game cap reached", flush=True); return
                if time.monotonic() - last_log >= 30:
                    print(f"{args.stage} seed={i + 1}/{args.seeds} total={len(seen)}", flush=True)
                    last_log = time.monotonic()
            if args.stage == "holdout":
                rows = [r for r in seen.values() if r["stage"] == "holdout" and r.get("artifact_sha") == ARTIFACT_SHA]
                lower = bootstrap_lower(rows, rng)
                print(f"holdout paired win-score lower bound={lower}", flush=True)


if __name__ == "__main__":
    main()
