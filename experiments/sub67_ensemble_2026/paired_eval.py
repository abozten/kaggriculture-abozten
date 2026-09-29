"""Resumable, paired full-game test of frozen v2f/v3f ensembles on CPU.

The official Kaggriculture interpreter runs every turn. Use the CPU backend:
the GPU batching helper replaces each candidate's two-network wrapper.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import random
import sys
import time

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_var] = "1"
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
S67 = ROOT / "submissions" / "submission_67"
OUT = HERE / "eval_run"
BASELINE = "s67_v2f"
CANDIDATES = ("s67_ens_market50", "s67_ens_full50")
OPPONENTS = ("s67_v2f", "s67_v3f", "sub66", "sub58", "pop_robust", "cha22")
SEED_BASE = {"dev": 710000001, "holdout": 810000001}
SEED_COUNT = {"dev": 12, "holdout": 24}
SEED_STRIDE = 1009
SMOKE_SEED = 24681357
sys.path.insert(0, str(S67 / "tools"))
sys.path.insert(0, str(ROOT / "submissions" / "submission_53" / "tools"))
sys.path.insert(0, str(ROOT))


def register():
    import gauntlet
    gauntlet.AGENTS["sub66"] = "submissions/submission_66/dist/main.py"
    gauntlet.AGENTS["sub58"] = "submissions/submission_58/dist/main.py"
    for name in (BASELINE, "s67_v3f", *CANDIDATES, *OPPONENTS):
        rel = gauntlet.AGENTS.get(name)
        if rel is None or not (ROOT / rel).is_file():
            raise FileNotFoundError(f"agent {name}: {rel}")


def crn_play(job):
    """Keep shop draws fixed across policies by giving weeds a separate RNG.

    gauntlet_fast runs one game at a time per process, so this process-local
    patch is installed and restored around each complete game.
    """
    import gauntlet_fast as GF
    from kaggle_environments.envs.kaggriculture import kaggriculture as K

    original = K._spawn_weeds
    calls = {}

    def spawn(farm, board_size, weed_chance, rng):
        state_key = hash(rng.getstate())
        nth = calls.get(state_key, 0)
        calls[state_key] = nth + 1
        return original(farm, board_size, weed_chance,
                        random.Random(hash((state_key, nth))))

    K._spawn_weeds = spawn
    try:
        row = GF.play(job)
        row["crn_weed_rng"] = 1
        return row
    finally:
        K._spawn_weeds = original


def seeds(stage):
    return [SEED_BASE[stage] + SEED_STRIDE * i for i in range(SEED_COUNT[stage])]


def check_seed_disjoint():
    index = S67 / "data2" / "index.jsonl"
    train = {json.loads(line)["seed"] for line in index.open(encoding="utf-8") if line.strip()}
    used = set(seeds("dev") + seeds("holdout") + [SMOKE_SEED])
    overlap = train & used
    if overlap:
        raise RuntimeError(f"evaluation seeds overlap archived BC data: {sorted(overlap)}")
    assert set(seeds("dev")).isdisjoint(seeds("holdout"))


def unique_jobs(policies, stage):
    jobs = []
    seen = set()
    for policy in policies:
        for opponent in OPPONENTS:
            for seed in seeds(stage):
                for job in ((policy, opponent, seed), (opponent, policy, seed)):
                    if job not in seen:
                        seen.add(job)
                        jobs.append(job)
    return jobs


def run_jobs(jobs, path, procs, threads, backend):
    path.parent.mkdir(exist_ok=True)
    done = set()
    if path.exists():
        for line in path.open(encoding="utf-8"):
            row = json.loads(line)
            if "error" not in row and row.get("status") == ["DONE", "DONE"]:
                done.add((row["a"], row["b"], row["seed"]))
    pending = [job for job in jobs if job not in done]
    print(f"{path.name}: {len(jobs)} requested, {len(pending)} pending; "
          f"{backend}, {procs} workers x {threads} threads", flush=True)
    if not pending:
        return
    if backend == "gpu":
        import bgauntlet as BG
        BG.run_jobs(pending, str(path), procs, threads, init="paired_eval:register")
        return
    started = time.monotonic()
    errors = 0
    with ProcessPoolExecutor(max_workers=procs, initializer=register) as pool, \
            path.open("a", encoding="utf-8", buffering=1) as output:
        futures = [pool.submit(crn_play, job) for job in pending]
        for completed, future in enumerate(as_completed(futures), 1):
            row = future.result()
            errors += "error" in row
            output.write(json.dumps(row) + "\n")
            if completed == 1 or completed % 10 == 0 or completed == len(pending):
                elapsed = max(time.monotonic() - started, 0.001)
                rate = completed / elapsed
                print(f"{path.name}: {completed}/{len(pending)} errors={errors} "
                      f"{rate * 60:.1f}/min ETA={(len(pending) - completed) / rate / 60:.1f}min", flush=True)


def read_rows(path):
    rows = {}
    errors = {}
    for line in path.open(encoding="utf-8"):
        row = json.loads(line)
        key = (row["a"], row["b"], row["seed"])
        if "error" in row or row.get("status") != ["DONE", "DONE"] or len(row.get("m", [])) != 2:
            if key not in rows:
                errors[key] = row
        else:
            rows[key] = row
            errors.pop(key, None)
    return rows, list(errors.values())


def win(margin):
    return 1.0 if margin > 0 else 0.5 if margin == 0 else 0.0


def policy_margin(rows, policy, opponent, seed, seat):
    key = (policy, opponent, seed) if seat == 0 else (opponent, policy, seed)
    row = rows.get(key)
    if row is None:
        raise KeyError(f"missing paired cell {key} seat={seat}")
    return float(row["m"][seat] - row["m"][1 - seat])


def score_stage(stage, policies, backend):
    path = OUT / f"{stage}.jsonl"
    rows, errors = read_rows(path)
    expected = unique_jobs(policies, stage)
    missing = [key for key in expected if key not in rows]
    if errors or missing:
        raise RuntimeError(f"{stage}: {len(errors)} error records and {len(missing)} missing jobs; "
                           f"first error={errors[0].get('error', '')[-300:] if errors else ''}")
    report = dict(stage=stage, seed_count=len(seeds(stage)), opponents=list(OPPONENTS),
                  baseline=BASELINE, candidates={}, errors=0, missing=0,
                  backend=backend,
                  note=("Full-game official-interpreter screen with separate weed RNG for common shop draws; "
                        "unmodified-interpreter and official ladder checks still required"
                        if backend == "cpu" else
                        "GPU-batched full-game screen; exact packaged NumPy and official ladder still required"))
    for candidate in policies:
        if candidate == BASELINE:
            continue
        cell = []
        by_opponent = {}
        for opponent in OPPONENTS:
            rec = []
            for seed in seeds(stage):
                for seat in (0, 1):
                    cand = policy_margin(rows, candidate, opponent, seed, seat)
                    base = policy_margin(rows, BASELINE, opponent, seed, seat)
                    rec.append(dict(seed=seed, seat=seat, candidate=cand, baseline=base,
                                    delta=cand - base, cand_win=win(cand), base_win=win(base)))
            cell.extend(rec)
            by_opponent[opponent] = dict(n=len(rec), mean_delta=float(np.mean([r["delta"] for r in rec])),
                                         candidate_win=float(np.mean([r["cand_win"] for r in rec])),
                                         baseline_win=float(np.mean([r["base_win"] for r in rec])))
        seed_means = np.array([np.mean([r["delta"] for r in cell if r["seed"] == seed])
                               for seed in seeds(stage)], np.float64)
        rng = np.random.default_rng(260928 + SEED_BASE[stage])
        boot = np.mean(rng.choice(seed_means, size=(4000, len(seed_means)), replace=True), axis=1)
        cand_w = float(np.mean([r["cand_win"] for r in cell]))
        base_w = float(np.mean([r["base_win"] for r in cell]))
        summary = dict(n=len(cell), mean_delta=float(np.mean(seed_means)),
                       seed_bootstrap_95=[float(x) for x in np.quantile(boot, [0.025, 0.975])],
                       candidate_win=cand_w, baseline_win=base_w, win_delta=cand_w - base_w,
                       favorable_flips=sum(r["cand_win"] > r["base_win"] for r in cell),
                       adverse_flips=sum(r["cand_win"] < r["base_win"] for r in cell),
                       by_opponent=by_opponent)
        report["candidates"][candidate] = summary
    dest = OUT / f"{stage}_summary.json"
    dest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("smoke", "dev", "holdout", "score-dev", "score-holdout"))
    ap.add_argument("--procs", type=int, default=max(1, min(2, (os.cpu_count() or 2) // 2)))
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--backend", choices=("cpu", "gpu"), default="cpu")
    args = ap.parse_args()
    if args.procs < 1 or args.threads < 1:
        ap.error("procs and threads must be positive")
    if args.backend != "cpu":
        ap.error("the ensemble requires exact CPU NumPy inference")
    register()
    check_seed_disjoint()
    if args.stage == "smoke":
        path = OUT / "smoke_crn.jsonl"
        smoke_jobs = [(BASELINE, BASELINE, SMOKE_SEED)] + [
            (candidate, BASELINE, SMOKE_SEED) for candidate in CANDIDATES]
        run_jobs(smoke_jobs, path, 1, 1, args.backend)
        rows, errors = read_rows(path)
        if errors or any(job not in rows for job in smoke_jobs):
            raise RuntimeError(f"smoke game failed: {errors[:1]}")
        shops = {tuple(rows[job]["shops"]) for job in smoke_jobs}
        if len(shops) != 1:
            raise RuntimeError(f"smoke shop schedules diverged: {shops}")
        print(f"smoke common shop schedule verified; baseline money "
              f"{rows[(BASELINE, BASELINE, SMOKE_SEED)]['m']}", flush=True)
        return
    stage = "holdout" if "holdout" in args.stage else "dev"
    if args.stage.startswith("score"):
        policies = [BASELINE, *CANDIDATES]
        if stage == "holdout":
            selected = json.loads((OUT / "holdout_selection.json").read_text(encoding="utf-8"))
            policies = [BASELINE, *selected["candidates"]]
        score_stage(stage, policies, args.backend)
        return
    if stage == "dev":
        policies = [BASELINE, *CANDIDATES]
    else:
        dev = json.loads((OUT / "dev_summary.json").read_text(encoding="utf-8"))
        selected = [name for name, s in dev["candidates"].items()
                    if s["mean_delta"] > 0 and s["win_delta"] >= 0]
        (OUT / "holdout_selection.json").write_text(json.dumps({"candidates": selected}, indent=2), encoding="utf-8")
        if not selected:
            print("No candidate passed the development screen; holdout skipped", flush=True)
            return
        policies = [BASELINE, *selected]
    run_jobs(unique_jobs(policies, stage), OUT / f"{stage}.jsonl", args.procs, args.threads, args.backend)
    score_stage(stage, policies, args.backend)


if __name__ == "__main__":
    main()
