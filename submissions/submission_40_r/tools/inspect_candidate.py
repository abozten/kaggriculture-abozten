"""Inspect candidate production and labor without the framework's replay copies."""
import collections
import contextlib
import importlib.util
import io
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from fastsim import agent_view, new_state  # noqa: E402
from kaggle_environments.envs.kaggriculture import kaggriculture as K  # noqa: E402


def load():
    spec = importlib.util.spec_from_file_location("inspect_candidate", ROOT / "submissions/submission_40_r/dist/main.py")
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


def main():
    mod = load()
    state, env = new_state(1000)
    actions = collections.Counter()
    orders = collections.Counter()
    for step in range(719):
        action = mod.candidate_agent(agent_view(state, 0))
        for command in [action["farmer"], *action["hands"]]:
            actions[command[0]] += 1
        for order in action["market"]:
            orders[order[0], order[1] if len(order) > 1 else ""] += 1
        state[0].action = action
        state[1].action = {"farmer": ["PASS"], "hands": [], "market": []}
        K.interpreter(state, env)
        state[0].observation.step = step + 1
        state[1].observation.step = step + 1
        if step in (0, 23, 47, 71, 95, 143, 287, 431, 575, 718):
            farm = state[0].observation.farms[0]
            tiles = collections.Counter(
                tile.get("crop", tile.get("animal", tile.get("kind")))
                for row in farm["tiles"] for tile in row if isinstance(tile, dict)
            )
            print(step, round(farm["money"]), len(farm["hands"]),
                  dict(state[0].observation.private["shed"]), dict(tiles), flush=True)
    print("actions", actions)
    print("orders", orders)


if __name__ == "__main__":
    main()
