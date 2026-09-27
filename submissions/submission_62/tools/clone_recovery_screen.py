"""Pinned candidate screen on Sub62 clone/similar losses from the current official batches.

Uses the prior Sub62 classifier: maximum non-weed tile distance <= 1 on days 0-5.
Recorded opponent actions stay fixed, so any result is diagnostic until checked on live games.
"""
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = ROOT / "submissions" / "submission_62"
RUNS = HERE / "runs" / "official62"
sys.path.insert(0, str(ROOT / "submissions" / "submission_60" / "tools"))

CANDIDATES = (
    "nc", "hf", "tf", "tj", "ts", "ts2", "hf+tf", "hf+ts",
    "dS", "dM", "dW", "dE", "dF", "dall", "h01", "nh28", "nh29", "gM",
    "hz24", "hz32", "hz60", "hz72", "hzoff",
)


def task(args):
    ep, candidate, replay_path, seat, official_margin = args
    import pinned
    agent = HERE / "build" / candidate / "main.py"
    if not agent.exists():
        agent = ROOT / "submissions" / "submission_63" / "build" / candidate / "main.py"
    result = pinned.run(str(replay_path), seat, str(agent))
    return {
        "episode": ep,
        "candidate": candidate,
        "opponent": result["rival"],
        "official_margin": official_margin,
        "pinned_margin": result["margin"],
        "delta": result["margin"] - official_margin,
        "shops_ok": result["shops_ok"],
        "seconds": result["secs"],
    }


def main():
    summary = [json.loads(line) for line in (RUNS / "summary.jsonl").open(encoding="utf-8")]
    anatomy = [json.loads(line) for line in (RUNS / "anat62.jsonl").open(encoding="utf-8")]
    meta = {int(row["episode"]): row for row in summary}
    paths = {int(path.name.split("-")[1]): path for path in (RUNS / "losses").glob("episode-*-replay.json")}
    jobs = []
    for row in anatomy:
        ep = int(row["ep"])
        record = meta[ep]
        if "PUBLIC" not in record["type"] or record["margin"] >= 0:
            continue
        if max(row["dist"][:6]) > 1:
            continue
        replay_path = paths[ep]
        source = json.load(replay_path.open(encoding="utf-8"))
        seat = source["info"]["TeamNames"].index("abozten")
        for candidate in CANDIDATES:
            jobs.append((ep, candidate, replay_path, seat, record["margin"]))
    out = RUNS / "clone_candidates.jsonl"
    done = set()
    if out.exists():
        done = {(r["episode"], r["candidate"]) for r in map(json.loads, out.open(encoding="utf-8"))}
    jobs = [job for job in jobs if (job[0], job[1]) not in done]
    print(f"jobs {len(jobs)}; existing {len(done)}", flush=True)
    # Windows multiprocessing can fail with WinError 5 in this workspace; keep it resumable and serial.
    with out.open("a", encoding="utf-8") as sink:
        for index, job in enumerate(jobs, 1):
            result = task(job)
            sink.write(json.dumps(result, ensure_ascii=False) + "\n")
            sink.flush()
            if index % 8 == 0:
                print(f"completed {index}/{len(jobs)}", flush=True)
    rows = [json.loads(line) for line in out.open(encoding="utf-8")]
    grouped = {}
    for row in rows:
        grouped.setdefault(row["candidate"], []).append(row)
    print("candidate summary")
    for candidate, values in sorted(grouped.items()):
        deltas = [row["delta"] for row in values]
        recovered = sum(row["pinned_margin"] > 0 for row in values)
        print(candidate, "n", len(values), "mean_delta", round(sum(deltas) / len(deltas)),
              "recovered", recovered, "still_lost", len(values) - recovered,
              "regressions", sum(delta < 0 for delta in deltas))


if __name__ == "__main__":
    main()
