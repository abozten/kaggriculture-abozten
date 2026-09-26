"""Resumable paired gauntlet for frozen Sub 58 and the wash guard.

Uses the official Kaggriculture interpreter through gauntlet_fast, with rg's
common-random-number patch so each seed has the same town sequence. Run from
the repository root: python submissions/submission_58/tools/gauntlet_all_serial.py
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "submissions" / "submission_53" / "tools"))
sys.path.insert(0, str(ROOT / "submissions" / "submission_58" / "tools"))
sys.path.insert(0, str(ROOT / "other_people" / "gods_mode"))
import gauntlet  # noqa: E402
import rg  # noqa: E402


EXTRA_PUBLIC = {
    "gods_mode": "other_people/gods_mode/main.py",
    "song_icefire": "other_people/song_icefire/main.py",
    "v47_public": "other_people/v47/main.py",
}
PUBLIC = (
    "v57", "v50", "ahmetberat", "fsv2", "v54", "pipe16",
    "pop_robust", "herd_safe", "wonderful", "cha22", "harvest_ledger",
    "shepherds", "evgen", "v9_4", "hybrid59", *EXTRA_PUBLIC,
)
LINEAGE = ("sub39", "sub40", "sub47", "sub48", "sub49", "sub50", "hs", "hs39np")
BASELINE = "xtb_ridge4"
CANDIDATE = "wash_guard_both"
SEEDS = (13033001, 13137730, 13242459, 13347188)
OUT = ROOT / "submissions" / "submission_58" / "runs" / "wash_guard_all_gauntlet.jsonl"
MANIFEST = OUT.with_suffix(".manifest.json")
LOG = OUT.with_suffix(".log")


def main():
    gauntlet.AGENTS.update(EXTRA_PUBLIC)
    shard = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    shards = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    candidate = sys.argv[3] if len(sys.argv) > 3 else CANDIDATE
    if not 0 <= shard < shards:
        raise ValueError("Expected: [shard_index] [shard_count]")
    opponents = tuple(name for i, name in enumerate(PUBLIC + LINEAGE) if i % shards == shard)
    out0 = OUT if candidate == CANDIDATE else OUT.with_name(candidate + "_all_gauntlet.jsonl")
    out = out0 if shard == 0 else out0.with_name(out0.stem + f".shard{shard}.jsonl")
    log_path = out.with_suffix(".log")
    hashes = {name: hashlib.sha256((ROOT / gauntlet.AGENTS[name]).read_bytes()).hexdigest()
              for name in (BASELINE, candidate, *PUBLIC, *LINEAGE)}
    manifest = {"baseline": BASELINE, "candidate": candidate,
                "public": PUBLIC, "lineage": LINEAGE, "seeds": SEEDS,
                "source_sha256": hashes, "crn": 1,
                "engine": "gauntlet_fast official interpreter"}
    manifest_path = out0.with_suffix(".manifest.json")
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        if old != json.loads(json.dumps(manifest)):
            raise RuntimeError("Existing gauntlet manifest differs; use a new output path")
    else:
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "m" in row and row.get("status") == ["DONE", "DONE"]:
                done.add((row["a"], row["b"], row["seed"]))
    jobs = []
    for opponent in opponents:
        for seed in SEEDS:
            for a, b in ((BASELINE, opponent), (opponent, BASELINE),
                         (candidate, opponent), (opponent, candidate)):
                jobs.append((a, b, seed))
    todo = [job for job in jobs if job not in done]
    print(f"opponents={len(opponents)} public={len(PUBLIC)} lineage={len(LINEAGE)} "
          f"jobs={len(jobs)} todo={len(todo)}", flush=True)
    rg.init(1)
    start = time.time()
    with out.open("a", encoding="utf-8", buffering=1) as output, \
            log_path.open("a", encoding="utf-8", buffering=1) as log:
        log.write(f"start {time.ctime()} todo={len(todo)}\n")
        for index, job in enumerate(todo, 1):
            result = rg.play(job)
            result["crn"] = 1
            output.write(json.dumps(result) + "\n")
            elapsed = time.time() - start
            line = (f"{index}/{len(todo)} {job} "
                    f"{result.get('m', result.get('error', '')[-160:])} "
                    f"{result.get('secs', 0)}s elapsed={elapsed:.0f}s")
            log.write(line + "\n")
            if index % 4 == 0 or "error" in result:
                print(line, flush=True)
        log.write(f"done {time.ctime()}\n")


if __name__ == "__main__":
    main()
