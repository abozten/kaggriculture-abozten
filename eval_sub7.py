"""Reproduce the Submission 7 numbers quoted in submissions/submission_7/README.md.

Runs games in parallel (one process per game), so a full sweep takes minutes
rather than the best part of an hour.

    python eval_sub7.py              # everything
    python eval_sub7.py bench        # 30-seed benchmark vs starter only
    python eval_sub7.py h2h          # head-to-head vs submissions 2-6 only
"""

import contextlib
import importlib.util
import io
import os
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

BENCH_SEEDS = [1000 + 10 * i for i in range(10)] + [2000 + 37 * i for i in range(20)]
H2H_SEEDS = [100, 200, 300, 400, 500, 600]
OPPONENTS = ["submission_2", "submission_3", "submission_4", "submission_5", "submission_6"]


def _load(name, alias):
    """Load a submission under a private module name so each game gets fresh globals."""
    if name in ("starter", "random", "pass"):
        return name
    spec = importlib.util.spec_from_file_location(alias, os.path.join(ROOT, "submissions", name, "main.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.agent


def _play(job):
    """Run one game; returns (label, seed, our_money, their_money)."""
    label, opponent, seed = job
    with contextlib.redirect_stdout(io.StringIO()):
        from kaggle_environments import make

        ours = _load("submission_7", "cand_s7")
        theirs = _load(opponent, "opp_" + opponent)
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([ours, theirs])
        farms = env.steps[-1][0].observation.farms
        return label, seed, farms[0]["money"], farms[1]["money"]


def _summarise(label, rows):
    ours = [r[2] for r in rows]
    wins = sum(1 for r in rows if r[2] > r[3])
    print(
        f"{label:<26} {wins:>2}/{len(rows)} wins   "
        f"median ${statistics.median(ours):>9,.0f}   mean ${statistics.mean(ours):>9,.0f}   "
        f"min ${min(ours):>9,.0f}   max ${max(ours):>9,.0f}"
    )


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    jobs = []
    if mode in ("all", "bench"):
        jobs += [("vs starter", "starter", s) for s in BENCH_SEEDS]
        jobs += [("(sub6 vs starter)", "starter", s) for s in BENCH_SEEDS]
    if mode in ("all", "h2h"):
        jobs += [(f"vs {o}", o, s) for o in OPPONENTS for s in H2H_SEEDS]

    # The sub6 baseline rows need a different candidate, so run them separately.
    baseline_jobs = [j for j in jobs if j[0].startswith("(sub6")]
    jobs = [j for j in jobs if not j[0].startswith("(sub6")]

    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 4) - 2)) as pool:
        results = list(pool.map(_play, jobs))
        baseline = list(pool.map(_play_baseline, baseline_jobs)) if baseline_jobs else []

    print("=" * 96)
    for label in dict.fromkeys(r[0] for r in results):
        _summarise(label, [r for r in results if r[0] == label])
    if baseline:
        _summarise("submission_6 vs starter", baseline)
    print("=" * 96)


def _play_baseline(job):
    label, opponent, seed = job
    with contextlib.redirect_stdout(io.StringIO()):
        from kaggle_environments import make

        ours = _load("submission_6", "base_s6")
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([ours, opponent])
        farms = env.steps[-1][0].observation.farms
        return label, seed, farms[0]["money"], farms[1]["money"]


if __name__ == "__main__":
    main()
