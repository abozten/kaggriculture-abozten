"""Resumable official-engine comparison of two farm.py directories, paired by plan/opponent/seed/seat.

Run from any directory. Results include source hashes, swallowed controller errors, action hashes,
successful plantings and router wall-clock cutoffs (which can invalidate reproducibility).
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import sys
import time

SUB = Path(__file__).resolve().parents[1]
ROOT = SUB.parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def play(job):
    source, plan, opponent, seed, seat, identity, deterministic = job
    started = time.perf_counter()
    os.chdir(ROOT)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        sys.path.insert(0, str(SUB.parent / "submission_50" / "tools"))
        import gauntlet
        gauntlet._CACHE.clear()
        source = Path(source)
        routing = load(source / "routing.py", "routing")
        farm = load(source / "farm.py", "farm_comparison")
        farm.PLAN = farm.PLANS[plan]
        if deterministic:
            # Research mode: both policies finish the same evaluation budget regardless of host load.
            farm.ROUTE_BUDGET = 60.0
        cutoffs = 0
        original = routing.Solver.out_of_time

        def checked(solver):
            nonlocal cutoffs
            result = original(solver)
            if result and routing.EVALS[0] <= solver.max_evals:
                cutoffs += 1
            return result

        routing.Solver.out_of_time = checked
        action_hash = hashlib.sha256()
        max_turn = 0.0

        def actor(obs, config):
            nonlocal max_turn
            t0 = time.perf_counter()
            action = farm.agent(obs, config)
            max_turn = max(max_turn, time.perf_counter() - t0)
            action_hash.update(json.dumps(action, sort_keys=True).encode())
            return action

        agents = [None, None]
        agents[seat], agents[1 - seat] = actor, gauntlet._agent(opponent)
        env = make("kaggriculture", configuration={"seed": seed, "episodeSteps": 720}, debug=False)
        env.run(agents)
    final = env.steps[-1]
    money = [f["money"] for f in final[0].observation.farms]
    placed, planted = Counter(), Counter()
    escapes = 0
    deaths = 0
    for previous, current in zip(env.steps, env.steps[1:]):
        old = previous[0].observation.farms[seat]["tiles"]
        new = current[0].observation.farms[seat]["tiles"]
        for arow, brow in zip(old, new):
            for a, b in zip(arow, brow):
                a = a if isinstance(a, dict) else {}
                b = b if isinstance(b, dict) else {}
                if b.get("kind") == "PLANT" and (a.get("kind") != "PLANT" or
                        (a.get("crop"), a.get("planted_day")) != (b["crop"], b["planted_day"])):
                    planted[b["crop"]] += 1
                if b.get("animal") and not a.get("animal"):
                    placed[b["animal"]] += 1
                if a.get("animal") and not b.get("animal"):
                    escapes += 1
                if a.get("kind") == "PLANT" and b.get("kind") == "WEED" and a.get("consecutive_unwatered", 0) >= 1:
                    deaths += 1
    log = farm._FARMS[seat].log
    ops, moves, idle = (sum(log[k]) for k in ("ops", "moves", "idle"))
    return dict(identity=identity, deterministic=deterministic, plan=plan, opponent=opponent, seed=seed, seat=seat,
                money=money[seat], opponent_money=money[1 - seat], margin=money[seat] - money[1 - seat],
                status=[s.status for s in final], errors=log.get("errors", []), steps=len(env.steps),
                planted=dict(planted), placed=dict(placed), escapes=escapes, drought_deaths=deaths,
                ops=ops, moves=moves, idle=idle, wall_cutoffs=cutoffs,
                max_turn_seconds=round(max_turn, 4), action_hash=action_hash.hexdigest(),
                seconds=round(time.perf_counter() - started, 2))


def summarize(rows):
    grouped = {}
    for row in rows:
        key = row["plan"], row["opponent"], row["seed"], row["seat"]
        grouped.setdefault(key, {})[row["variant"]] = row
    pairs = []
    for key, pair in grouped.items():
        if len(pair) != 2:
            continue
        a, b = pair["baseline"], pair["candidate"]
        pairs.append(dict(plan=key[0], opponent=key[1], seed=key[2], seat=key[3],
                          delta=b["margin"] - a["margin"], baseline=a["margin"], candidate=b["margin"]))
    summary = {"games": len(rows), "pairs": len(pairs),
               "failures": sum(bool(r["errors"]) or r["status"] != ["DONE", "DONE"] or r["steps"] != 720 for r in rows),
               "wall_cutoffs": sum(r["wall_cutoffs"] for r in rows), "groups": []}
    if pairs:
        summary.update(mean_delta=sum(p["delta"] for p in pairs) / len(pairs),
                       favorable_flips=sum(p["baseline"] <= 0 < p["candidate"] for p in pairs),
                       adverse_flips=sum(p["candidate"] <= 0 < p["baseline"] for p in pairs))
        seeds = sorted({p["seed"] for p in pairs})
        by_seed = {s: [p["delta"] for p in pairs if p["seed"] == s] for s in seeds}
        if len(seeds) > 1:
            rng = random.Random(52)
            means = []
            for _ in range(10000):
                values = [d for s in rng.choices(seeds, k=len(seeds)) for d in by_seed[s]]
                means.append(sum(values) / len(values))
            means.sort()
            summary["seed_bootstrap_95"] = [means[249], means[9749]]
    for plan, opponent in sorted({(p["plan"], p["opponent"]) for p in pairs}):
        ps = [p for p in pairs if (p["plan"], p["opponent"]) == (plan, opponent)]
        summary["groups"].append(dict(plan=plan, opponent=opponent, pairs=len(ps),
            mean_delta=sum(p["delta"] for p in ps) / len(ps), min_delta=min(p["delta"] for p in ps),
            positive=sum(p["delta"] > 0 for p in ps), negative=sum(p["delta"] < 0 for p in ps),
            baseline_wins=sum(p["baseline"] > 0 for p in ps), candidate_wins=sum(p["candidate"] > 0 for p in ps)))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=SUB / "src")
    parser.add_argument("--plans", default="fidelity,sub50")
    parser.add_argument("--opponents", default="herd_safe")
    parser.add_argument("--seeds", default="5200001")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--deterministic", action="store_true", help="Use a large router deadline in both policies; research only.")
    parser.add_argument("--reuse-baseline", type=Path, help="Reuse matching deterministic baseline games from an earlier comparison.")
    args = parser.parse_args()
    sources = {name: path.resolve() for name, path in (("baseline", args.baseline), ("candidate", args.candidate))}
    identity = {name: {file: digest(path / file) for file in ("farm.py", "routing.py")} for name, path in sources.items()}
    sys.path.insert(0, str(SUB.parent / "submission_50" / "tools"))
    import gauntlet
    opponents = args.opponents.split(",")
    identity["opponents"] = {name: digest(ROOT / gauntlet.AGENTS[name]) for name in opponents}
    spec = importlib.util.find_spec("kaggle_environments")
    engine = Path(spec.origin).parent / "envs" / "kaggriculture" / "kaggriculture.py"
    identity["engine"] = digest(engine)
    identity["deterministic"] = args.deterministic
    args.output.parent.mkdir(parents=True, exist_ok=True)
    manifest = args.output.with_suffix(".manifest.json")
    if manifest.exists() and json.loads(manifest.read_text()) != identity:
        raise SystemExit("Source changed; use a fresh output file.")
    manifest.write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")
    rows = [json.loads(line) for line in args.output.read_text(encoding="utf-8").splitlines()] if args.output.exists() else []
    done = {(r["variant"], r["plan"], r["opponent"], r["seed"], r["seat"]) for r in rows}
    if args.reuse_baseline:
        cached_identity = json.loads(args.reuse_baseline.with_suffix(".manifest.json").read_text())
        if not args.deterministic or any(cached_identity[k] != identity[k] for k in ("baseline", "engine", "deterministic")) \
                or any(cached_identity["opponents"].get(k) != identity["opponents"][k] for k in opponents):
            raise SystemExit("Baseline cache must match source, engine, opponents and deterministic mode.")
        with args.output.open("a", encoding="utf-8") as output:
            for line in args.reuse_baseline.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                key = row["variant"], row["plan"], row["opponent"], row["seed"], row["seat"]
                if row["variant"] == "baseline" and row["plan"] in args.plans.split(",") \
                        and row["opponent"] in opponents and row["seed"] in map(int, args.seeds.split(",")) \
                        and key not in done and row["status"] == ["DONE", "DONE"] and not row["errors"] \
                        and not row["wall_cutoffs"]:
                    output.write(json.dumps(row) + "\n")
                    rows.append(row)
                    done.add(key)
    jobs, labels = [], []
    for plan in args.plans.split(","):
        for opponent in opponents:
            for seed in map(int, args.seeds.split(",")):
                for seat in (0, 1):
                    for variant, source in sources.items():
                        if (variant, plan, opponent, seed, seat) not in done:
                            jobs.append((str(source), plan, opponent, seed, seat, identity[variant], args.deterministic))
                            labels.append(variant)
    print(f"Running {len(jobs)} games; {len(rows)} cached", flush=True)
    with contextlib.ExitStack() as stack:
        results = map(play, jobs) if args.workers == 1 else stack.enter_context(ProcessPoolExecutor(args.workers)).map(play, jobs)
        output = stack.enter_context(args.output.open("a", encoding="utf-8", buffering=1))
        for variant, row in zip(labels, results):
            row["variant"] = variant
            rows.append(row)
            output.write(json.dumps(row) + "\n")
            print(f"{len(rows)} {variant} {row['plan']} {row['opponent']} {row['seed']} seat={row['seat']} "
                  f"margin={row['margin']:.0f} errors={len(row['errors'])} cutoffs={row['wall_cutoffs']}", flush=True)
    report = summarize(rows)
    args.output.with_suffix(".summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
