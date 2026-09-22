"""Create the reviewable economics report from resumable game logs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import statistics

from economics_search import ROOT, bootstrap_lower

SUB = ROOT / "submissions/submission_40_r"


def read(name):
    path = SUB / name
    if not path.exists(): return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pair(rows, contender="candidate", reference="baseline"):
    cells = {}
    for row in rows:
        key = row["seed"], row["opponent"], row["seat"]
        cells.setdefault(key, {})[row["policy"]] = row
    matched = [(v[contender], v[reference]) for v in cells.values()
               if contender in v and reference in v]
    return matched


def score(matched):
    if not matched: return "no complete paired cells"
    candidate = [a for a, _ in matched]
    baseline = [b for _, b in matched]
    ci = bootstrap_lower(candidate + baseline, random.Random(20260922))
    mean_delta = statistics.mean(a["margin"] - b["margin"] for a, b in matched)
    flips_up = sum(a["win_score"] > b["win_score"] for a, b in matched)
    flips_down = sum(a["win_score"] < b["win_score"] for a, b in matched)
    failures = sum(a.get("errors", 0) for a in candidate)
    return (f"{len(matched)} paired games; win score "
            f"{statistics.mean(a['win_score'] for a in candidate):.3f} vs "
            f"{statistics.mean(b['win_score'] for b in baseline):.3f}; "
            f"mean margin delta {mean_delta:+,.1f}; favorable/adverse flips "
            f"{flips_up}/{flips_down}; seed-bootstrap 95% lower bound "
            f"{ci:+.3f}; candidate runtime failures {failures}")


def main():
    economy = read("economic_benchmark.jsonl")
    floor = read("floor_benchmark.jsonl")
    old = {(r["seed"], r["opponent"], r["seat"], r["policy"]): r for r in economy}
    floor_vs_old = []
    floor_vs_baseline = []
    for item in floor:
        key = item["seed"], item["opponent"], item["seat"]
        updated = dict(item, policy="candidate")
        if (*key, "candidate") in old:
            floor_vs_old += [updated, dict(old[*key, "candidate"], policy="baseline")]
        if (*key, "baseline") in old:
            floor_vs_baseline += [updated, old[*key, "baseline"]]
    holdout = read("holdout_economics.jsonl")
    for suffix in ("04", "06", "08"):
        holdout += read(f"holdout_part_{suffix}.jsonl")
    unique = {(r["seed"], r["opponent"], r["seat"], r["policy"]): r for r in holdout}
    holdout = list(unique.values())
    search = [r for r in read("search_results.jsonl")
              if r.get("artifact_sha") == hashlib.sha256((SUB / "dist/main.py").read_bytes()).hexdigest()]
    top_margin = max((r["margin"] for r in search), default=None)
    profile = json.loads((SUB / "profile_report.json").read_text(encoding="utf-8"))
    profile_summary = "; ".join(
        f"{label}: bank {value['money']:,.0f}, sales {value['sell_revenue']:,.0f}, "
        f"harvest actions {value['actions'].get('HARVEST', 0)}"
        for label, value in profile.items())
    artifact_hash = hashlib.sha256((SUB / "dist/main.py").read_bytes()).hexdigest()
    report = f"""# Economics experiment result

The modular agent uses corrected post-buy prices, executable market fills,
physical-stock sale clamps, and the standard 30% premium sale floor. The frozen
Submission 40 bundle is the paired benchmark. The new whole-season scheduler
remains disabled because it did not qualify for validation.

## Paired live results

- Accounting changes with the old high sale floors: {score(pair(economy))}.
- Lower premium floors against the same corrected agent: {score(pair(floor_vs_old))}.
- Lower premium floors against frozen Submission 40: {score(pair(floor_vs_baseline))}.
- Fresh holdout of the final package: {score(pair(holdout))}.

The live panel contains frozen Submission 40, Submission 39, v54, pipe16, and
ahmetberat, in both seats. Each reported score is from paired seeds and opponent
cells. The bootstrap samples seed clusters; it does not treat individual games
on one seed as independent.

## New farm scheduler screen

{len(search)} full games on the final build against the frozen live baseline;
best margin {top_margin:+,.0f} coins. The first-round stop rule fired, so the
planned 4,000-game validation and 2,500-game holdout were not spent on an
unqualified scheduler. One passive-game diagnosis: {profile_summary}.
The search used the exact C++ engine with the Python planner providing actions;
a second native C++ copy of the losing planner was not built after this screen.

## Delivery

Build SHA-256: `{artifact_hash}`. Kaggle archive:
`dist/submission.tar.gz`. It contains root `main.py`; `agent` is the corrected
legacy strategy, and `candidate_agent` is the disabled whole-season experiment.
The C++ engine is local evaluation code and is not shipped. No competition
submission was made.
"""
    (SUB / "ECONOMICS_REPORT.md").write_text(report, encoding="utf-8")
    print(report, flush=True)


if __name__ == "__main__":
    main()
