"""Score the 26-opponent paired Sub 58 gauntlet after all shards finish."""
import json
from pathlib import Path
from statistics import mean, median
import sys

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "submissions" / "submission_58" / "runs"
NAME = sys.argv[1] if len(sys.argv) > 1 else "wash_guard"
BASE = RUNS / (NAME + "_all_gauntlet.jsonl")
MANIFEST = json.loads(BASE.with_suffix(".manifest.json").read_text(encoding="utf-8"))
FILES = [BASE, *(BASE.with_name(BASE.stem + f".shard{i}.jsonl") for i in range(1, 6))]


def main():
    rows = [json.loads(line) for file in FILES for line in file.read_text(encoding="utf-8").splitlines()]
    opponents = list(MANIFEST["public"]) + list(MANIFEST["lineage"])
    seeds = MANIFEST["seeds"]
    baseline, candidate = MANIFEST["baseline"], MANIFEST["candidate"]
    games = {}
    for r in rows:
        if "m" not in r or r.get("status") != ["DONE", "DONE"]:
            raise RuntimeError(f"Failed game: {r}")
        key = (r["a"], r["b"], r["seed"])
        if key in games:
            raise RuntimeError(f"Duplicate game: {key}")
        games[key] = r
    expected = len(opponents) * len(seeds) * 4
    if len(games) != expected:
        raise RuntimeError(f"Expected {expected} complete games; found {len(games)}")
    report = []
    all_delta = []
    for opponent in opponents:
        margins = {baseline: [], candidate: []}
        deltas = []
        changed = []
        for seed in seeds:
            for seat in (0, 1):
                for agent in (baseline, candidate):
                    key = (agent, opponent, seed) if seat == 0 else (opponent, agent, seed)
                    row = games[key]
                    m = row["m"]
                    margins[agent].append(m[seat] - m[1 - seat])
                b, c = margins[baseline][-1], margins[candidate][-1]
                delta = c - b
                deltas.append(delta)
                all_delta.append(delta)
                if delta:
                    changed.append({"seed": seed, "seat": seat, "base": b, "candidate": c, "delta": delta})
        report.append({"opponent": opponent,
                       "group": "public" if opponent in MANIFEST["public"] else "lineage",
                       "baseline_median_margin": median(margins[baseline]),
                       "candidate_median_margin": median(margins[candidate]),
                       "delta_mean": mean(deltas), "delta_median": median(deltas),
                       "baseline_wins": sum(x > 0 for x in margins[baseline]),
                       "candidate_wins": sum(x > 0 for x in margins[candidate]),
                       "pairs": len(deltas), "changed": changed})
    data = {"games": len(games), "pairs": len(all_delta), "mean_delta": mean(all_delta),
            "median_delta": median(all_delta), "changed_pairs": sum(x != 0 for x in all_delta),
            "opponents": report}
    path = RUNS / (NAME + "_all_gauntlet_score.json")
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"{data['games']} games, {data['pairs']} pairs, changed={data['changed_pairs']}, "
          f"mean delta={data['mean_delta']:+,.1f}, median delta={data['median_delta']:+,.1f}")
    print("opponent          group    base median   guard median   delta mean  wins b/c  changed")
    for r in report:
        print(f"{r['opponent']:17} {r['group']:7} {r['baseline_median_margin']:11,.0f} "
              f"{r['candidate_median_margin']:13,.0f} {r['delta_mean']:11,.0f} "
              f"{r['baseline_wins']}/{r['candidate_wins']} {len(r['changed'])}")


if __name__ == "__main__":
    main()
