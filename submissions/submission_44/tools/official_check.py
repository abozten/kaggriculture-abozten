"""Small paired check of the packed agent in installed kaggle-environments."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]
AGENTS = {
    "sub43": ROOT / "submissions/submission_43/dist/main.py",
    "sub44": HERE / "dist/main.py",
    "sub39": ROOT / "submissions/submission_39/main.py",
    "sub40": ROOT / "submissions/submission_40/dist/main.py",
    "v54": ROOT / "other_people/v54/main.py",
    "pipe16": ROOT / "other_people/pipe16/main.py",
    "v50": ROOT / "other_people/v50/main.py",
}


def load(path: Path, tag: str):
    spec = importlib.util.spec_from_file_location(tag, path)
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec.loader.exec_module(module)
    return module.agent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=630000)
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--opponents", nargs="+", default=["sub39", "v54"])
    parser.add_argument("--out", type=Path, default=HERE / "official_check.jsonl")
    args = parser.parse_args()
    with contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
    rows = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line] if args.out.exists() else []
    seen = {(r["seed"], r["opponent"], r["seat"], r["variant"]) for r in rows}
    with args.out.open("a", encoding="utf-8", buffering=1) as output:
        for seed in range(args.start, args.start + args.seeds):
            for opponent in args.opponents:
                for seat in (0, 1):
                    for variant in ("sub43", "sub44"):
                        key = seed, opponent, seat, variant
                        if key in seen:
                            continue
                        actions = [None, None]
                        actions[seat] = load(AGENTS[variant], f"official_{variant}_{seed}_{seat}")
                        actions[1 - seat] = load(AGENTS[opponent], f"official_{opponent}_{seed}_{seat}")
                        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
                        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                            env.run(actions)
                        final = env.steps[-1]
                        money = [final[i]["observation"]["farms"][i]["money"] for i in (0, 1)]
                        row = dict(seed=seed, opponent=opponent, seat=seat, variant=variant,
                                   artifact_sha256=hashlib.sha256(AGENTS[variant].read_bytes()).hexdigest(),
                                   mine=money[seat], theirs=money[1 - seat],
                                   margin=money[seat] - money[1 - seat],
                                   statuses=[final[i]["status"] for i in (0, 1)])
                        output.write(json.dumps(row, separators=(",", ":")) + "\n")
                        rows.append(row)
            print(f"seed={seed} games={len(rows)}", flush=True)
    for opponent in args.opponents:
        for variant in ("sub43", "sub44"):
            subset = [r["margin"] for r in rows if r["opponent"] == opponent and r["variant"] == variant
                      and args.start <= r["seed"] < args.start + args.seeds]
            print(opponent, variant, "games", len(subset), "median", statistics.median(subset), flush=True)


if __name__ == "__main__":
    main()
