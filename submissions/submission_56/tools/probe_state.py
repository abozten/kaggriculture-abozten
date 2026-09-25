"""Check whether an official replay observation can seed an exact local continuation."""
import contextlib
import io
import json
import sys

from kaggle_environments import make
from kaggle_environments.utils import structify


def main(path, step=144, duration=1):
    replay = json.load(open(path, encoding="utf-8"))
    rows = replay["steps"]
    seed = replay["info"]["seed"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make("kaggriculture", configuration={"seed": seed, "episodeSteps": 720}, debug=False)
        env.reset()
        env.state = structify(rows[step])
        env.steps = [None] * step + [env.state]
        for t in range(step + 1, step + duration + 1):
            env.step([rows[t][p].get("action") or {} for p in (0, 1)])
    actual = env.state[0].observation
    expected = rows[step + duration][0]["observation"]
    fields = ("farms", "market", "town", "step", "day", "hour")
    matches = {name: actual[name] == expected[name] for name in fields}
    privates = [env.state[p].observation.private == rows[step + duration][p]["observation"]["private"] for p in (0, 1)]
    print(matches)
    print("private", privates)
    assert all(matches.values()) and all(privates), "Recorded actions did not reproduce this replay window"


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 144,
         int(sys.argv[3]) if len(sys.argv) > 3 else 1)
