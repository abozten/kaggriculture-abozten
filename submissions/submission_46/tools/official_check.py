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
import copy
import importlib.metadata

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]
AGENTS = {
    "sub44": ROOT / "submissions/submission_44/dist/main.py",
    "sub46": HERE / "dist/main.py",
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
    parser.add_argument("--candidate", type=Path, help="Optional isolated research artifact")
    parser.add_argument("--seats", type=int, nargs="+", default=[0, 1], choices=[0, 1])
    parser.add_argument("--direct", action="store_true", help="Call installed interpreter directly; bypass framework validation and timeouts")
    parser.add_argument("--start", type=int, default=630000)
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--opponents", nargs="+", default=["sub39", "v54"])
    parser.add_argument("--out", type=Path, default=HERE / "official_check.jsonl")
    args = parser.parse_args()
    if args.candidate:
        AGENTS["sub46"] = args.candidate.resolve()
    with contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
    rows = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line] if args.out.exists() else []
    for row in rows:
        assert row["artifact_sha256"] == hashlib.sha256(AGENTS[row["variant"]].read_bytes()).hexdigest(), "artifact changed; use a fresh output file"
        assert row.get("engine") == ("official-direct" if args.direct else "official-framework"), "engine changed"
        assert row.get("opponent_sha256") == hashlib.sha256(AGENTS[row["opponent"]].read_bytes()).hexdigest(), "opponent changed"
    seen = {(r["seed"], r["opponent"], r["seat"], r["variant"]) for r in rows}
    with args.out.open("a", encoding="utf-8", buffering=1) as output:
        for seed in range(args.start, args.start + args.seeds):
            for opponent in args.opponents:
                for seat in args.seats:
                    for variant in ("sub44", "sub46"):
                        key = seed, opponent, seat, variant
                        if key in seen:
                            continue
                        actions = [None, None]
                        actions[seat] = load(AGENTS[variant], f"official_{variant}_{seed}_{seat}")
                        actions[1 - seat] = load(AGENTS[opponent], f"official_{opponent}_{seed}_{seat}")
                        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
                        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                            if args.direct:
                                # Same installed Python interpreter; no alternate game model.
                                for step in range(719):
                                    observations = []
                                    for player in (0, 1):
                                        obs = copy.deepcopy(env.state[player].observation)
                                        for key in ("farms", "market", "town", "day", "hour"):
                                            obs[key] = copy.deepcopy(env.state[0].observation[key])
                                        obs["step"] = step
                                        observations.append(obs)
                                    chosen = [actions[i](observations[i]) for i in (0, 1)]
                                    for i in (0, 1):
                                        env.state[i].action = chosen[i]
                                        env.state[i].observation.step = step
                                    env.state = env.interpreter(env.state, env)
                                    if env.done:
                                        break
                            else:
                                env.run(actions)
                        final = env.state
                        money = [final[i]["observation"]["farms"][i]["money"] for i in (0, 1)]
                        row = dict(seed=seed, opponent=opponent, seat=seat, variant=variant,
                                   engine="official-direct" if args.direct else "official-framework",
                                   engine_version=importlib.metadata.version("kaggle-environments"),
                                   opponent_sha256=hashlib.sha256(AGENTS[opponent].read_bytes()).hexdigest(),
                                   mpc_errors=actions[seat].__globals__["_SUB40C_REPORT"]["mpc_errors"],
                                   artifact_sha256=hashlib.sha256(AGENTS[variant].read_bytes()).hexdigest(),
                                   mine=money[seat], theirs=money[1 - seat],
                                   margin=money[seat] - money[1 - seat],
                                   statuses=[final[i]["status"] for i in (0, 1)])
                        output.write(json.dumps(row, separators=(",", ":")) + "\n")
                        rows.append(row)
            print(f"seed={seed} games={len(rows)}", flush=True)
    for opponent in args.opponents:
        for variant in ("sub44", "sub46"):
            subset = [r["margin"] for r in rows if r["opponent"] == opponent and r["variant"] == variant
                      and args.start <= r["seed"] < args.start + args.seeds]
            print(opponent, variant, "games", len(subset), "median", statistics.median(subset), flush=True)


if __name__ == "__main__":
    main()

