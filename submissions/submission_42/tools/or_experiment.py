"""Isolated route and market optimizer experiments for Submission 42.

Run from the repository root, for example:
    python submissions/submission_42/tools/or_experiment.py route101 sub39 700 0
"""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "submissions" / "submission_42" / "src"
sys.path.insert(0, str(PKG))
from kaggriculture.layers import sub40c, sub42  # noqa: E402


OPPONENTS = {
    "sub39": ROOT / "submissions" / "submission_39" / "main.py",
    "v54": ROOT / "other_people" / "v54" / "main.py",
    "v47": ROOT / "other_people" / "v47" / "main.py",
}


def load_opponent(name):
    spec = importlib.util.spec_from_file_location("or_opponent_" + name, OPPONENTS[name])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.agent


def candidate(variant, record):
    if variant in ("route101", "route3"):
        parent_router = sub40c._IMPL.chassis.router
        replacement = 101 if variant == "route101" else 3

        def router(obs, step, state):
            route = parent_router(obs, step, state)
            if step == 144:
                record["parent_route"] = route
                record["shops"] = (obs.get("town") or {}).get("unlocked_shops", [])[:2]
            if 144 <= step < 648 and state.get("route") == 9:
                state["route"] = replacement
                record["route_changed"] = True
                return replacement
            return route

        sub40c._IMPL.chassis.router = router
    elif variant == "marginal":
        parent_compile = sub40c._sub40c_compile_orders

        def compile_marginal(*args, **kwargs):
            sub40c.LITE_MODE = False
            try:
                return parent_compile(*args, **kwargs)
            finally:
                sub40c.LITE_MODE = True

        sub40c._sub40c_compile_orders = compile_marginal
    elif variant != "baseline":
        raise ValueError(variant)
    return sub42.agent


def main():
    variant, opponent, seed, seat = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    horizon = int(sys.argv[5]) if len(sys.argv) > 5 else 720
    record = {"variant": variant, "opponent": opponent, "seed": seed, "seat": seat}
    pair = [None, None]
    pair[seat] = candidate(variant, record)
    pair[1 - seat] = load_opponent(opponent)
    start = time.time()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration={"episodeSteps": horizon, "seed": seed}, debug=False)
        env.run(pair)
    last = env.steps[-1]
    money = [last[i]["observation"]["farms"][i]["money"] for i in (0, 1)]
    record.update(ours=money[seat], theirs=money[1 - seat], margin=money[seat] - money[1 - seat],
                  seconds=round(time.time() - start, 1),
                  mpc_errors=sub40c._SUB40C_REPORT["mpc_errors"])
    print(json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
