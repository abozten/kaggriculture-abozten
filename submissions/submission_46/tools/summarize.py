"""Validate paired result integrity and report margin deltas."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics
import random


def summarize(path, candidate_name="sub46"):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    cells = defaultdict(dict)
    identities = defaultdict(set)
    for row in rows:
        key = row["seed"], row["opponent"], row["seat"]
        assert row["variant"] not in cells[key], ("duplicate", key)
        assert row["statuses"] == ["DONE", "DONE"], row
        assert row.get("mpc_errors", 0) == 0, row
        cells[key][row["variant"]] = row
        identities[row["variant"]].add(row["artifact_sha256"])
    assert all(len(values) == 1 for values in identities.values()), "mixed artifacts"
    assert all(set(cell) == {"sub44", candidate_name} for cell in cells.values()), "incomplete pairs"
    output = {}
    for opponent in ["all"] + sorted({key[1] for key in cells}):
        subset = [cell for key, cell in cells.items() if opponent == "all" or key[1] == opponent]
        old = [cell["sub44"]["margin"] for cell in subset]
        new = [cell[candidate_name]["margin"] for cell in subset]
        delta = [b - a for a, b in zip(old, new)]
        score = lambda margin: 1.0 if margin > 0 else (0.5 if margin == 0 else 0.0)
        output[opponent] = dict(
            baseline_win_score=statistics.mean(map(score, old)),
            candidate_win_score=statistics.mean(map(score, new)),
            baseline_ties=sum(a == 0 for a in old),
            candidate_ties=sum(b == 0 for b in new),
            improved_results=sum(score(b) > score(a) for a, b in zip(old, new)),
            worsened_results=sum(score(b) < score(a) for a, b in zip(old, new)),
            pairs=len(delta),
            mean_delta=statistics.mean(delta),
            median_delta=statistics.median(delta),
            worst_delta=min(delta),
            best_delta=max(delta),
            baseline_wins=sum(a > 0 for a in old),
            candidate_wins=sum(b > 0 for b in new),
            favorable_flips=sum(a <= 0 < b for a, b in zip(old, new)),
            adverse_flips=sum(b <= 0 < a for a, b in zip(old, new)),
        )
    output["seed_means"] = {
        str(seed): statistics.mean(
            cell[candidate_name]["margin"] - cell["sub44"]["margin"]
            for key, cell in cells.items()
            if key[0] == seed
        )
        for seed in sorted({key[0] for key in cells})
    }
    seed_means = list(output["seed_means"].values())
    rng = random.Random(45)
    boot = sorted(statistics.mean(rng.choices(seed_means, k=len(seed_means))) for _ in range(10000))
    output["seed_bootstrap_95_interval"] = [boot[250], boot[9749]]
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--candidate", default="sub46")
    args = parser.parse_args()
    print(json.dumps(summarize(args.input, args.candidate), indent=2))

