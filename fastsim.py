"""Drive the official kaggriculture interpreter directly, without the framework.

`Environment.run` is not slow because the game is slow. Per step it validates
both actions against a JSON schema, copies every agent state, installs stdout and
stderr redirects, and appends a full snapshot of the board to `env.steps` -- the
snapshot alone is 720 copies of a 10x10 grid plus both private states. None of
that is needed to score a plan.

This module keeps the official `interpreter` -- the actual game rules, unchanged,
so results stay exact -- and drops everything around it. It is the enabling piece
for any search or optimisation over plans: those need rollouts by the thousand,
and 2.5s each is the difference between an overnight run and an infeasible one.

    python fastsim.py            # verify against the official engine, then time it
"""

import contextlib
import copy
import io
import os
import sys
import time

from kaggle_environments import make
from kaggle_environments.envs.kaggriculture import kaggriculture as K
from kaggle_environments.utils import structify


class FastEnv:
    """The handful of attributes the interpreter actually reads off `env`.

    `info` is written to, not just read: `resolve_episode_seed` stores the seed
    there and scrubs it from the configuration so agents cannot see it.
    """

    __slots__ = ("configuration", "done", "steps", "info")

    def __init__(self, configuration):
        self.configuration = configuration
        self.done = False
        self.steps = []
        self.info = {}


_CONFIG_CACHE = {}


def _config_template(episode_steps, overrides):
    """Build a validated configuration once and reuse it.

    `make()` runs the whole schema over the configuration, which is far more
    expensive than a rollout. Do it once per distinct configuration and deep-copy
    from there.
    """
    key = (episode_steps, tuple(sorted(overrides.items(), key=lambda kv: kv[0])))
    if key not in _CONFIG_CACHE:
        config = {"episodeSteps": episode_steps}
        config.update(overrides)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            env = make("kaggriculture", configuration=config, debug=False)
        _CONFIG_CACHE[key] = env.configuration
    return _CONFIG_CACHE[key]


def new_state(seed=700, episode_steps=720, **overrides):
    """A freshly initialised two-player state, via the engine's own setup path."""
    config = copy.deepcopy(_config_template(episode_steps, overrides))
    config["seed"] = seed
    fast = FastEnv(config)
    state = structify([
        {"observation": {"player": i, "step": 0}, "action": None,
         "status": "ACTIVE", "reward": 0}
        for i in range(2)
    ])
    K._initialize(state, fast)
    return state, fast


def agent_view(state, position):
    """The observation the framework would hand this agent.

    `Environment.__get_shared_state` deep-copies the agent's own state and then
    overwrites every property flagged `shared` in the schema from player 0's --
    for kaggriculture that is farms, market, town, day and hour, while `player`
    and `private` stay per-agent. Player 0's state already *is* the shared one.

    The deep copy is skipped. It is the single most expensive thing the
    framework does per step, and it only defends against an agent mutating its
    own observation. Offline search controls both agents, so that trade is
    fine here -- but it is why this module is not a grading harness.
    """
    base = state[0].observation
    if position == 0:
        return base
    # Struct keeps __dict__ in sync for attribute access, so rebuild through its
    # kwargs constructor rather than dict.update. Sub-objects are already
    # structified and are shared, not copied.
    view = type(base)(**base)
    view.player = position
    view.private = state[position].observation["private"]
    return view


def rollout(agents, seed=700, episode_steps=720, **overrides):
    """Play one full episode and return both final banks.

    Agents are plain callables here: no timeout enforcement, no stdout capture,
    no schema validation. A buggy agent raises instead of being scored as an
    error -- correct for offline search, wrong for grading.
    """
    state, env = new_state(seed, episode_steps, **overrides)
    for step in range(1, episode_steps):
        for i, agent_state in enumerate(state):
            agent_state.action = agents[i](agent_view(state, i))
        K.interpreter(state, env)
        # Core owns the step counter, not the interpreter: it assigns
        # `len(env.steps)` after every interpreter call.
        state[0].observation.step = step
        if all(s.status != "ACTIVE" for s in state):
            env.done = True
            break
    farms = state[0].observation.farms
    return farms[0]["money"], farms[1]["money"]


def _official(agents, seed, episode_steps=720):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make("kaggriculture", configuration={"episodeSteps": episode_steps,
                                                   "seed": seed}, debug=False)
        env.run(agents)
    farms = env.steps[-1][0].observation.farms
    return farms[0]["money"], farms[1]["money"]


def _load(path, alias):
    import importlib.util

    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module.agent


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    # Use the packaged submission: it loads correctly with or without __file__.
    chassis = os.path.join(root, "submissions", "submission_10", "main.py")

    # Correctness first: a fast simulator that disagrees with the engine is a
    # machine for producing plans that only win in simulation.
    print("Equivalence against the official engine:")
    ok = True
    for seed in (700, 900, 5000):
        want = _official([chassis, "starter"], seed)
        got = rollout([_load(chassis, "fa_%d" % seed), K.starter_agent], seed)
        match = want == got
        ok = ok and match
        print("  seed %5d  official %s   fast %s   match=%s" % (
            seed, tuple(format(v, ",.0f") for v in want),
            tuple(format(v, ",.0f") for v in got), match))
    if not ok:
        raise SystemExit("fast path diverges from the official engine")

    print("\nThroughput (chassis vs starter, seed 700):")
    t0 = time.time()
    _official([chassis, "starter"], 700)
    official = time.time() - t0
    agent = _load(chassis, "fa_timed")
    t0 = time.time()
    reps = 3
    for _ in range(reps):
        rollout([agent, K.starter_agent], 700)
    fast = (time.time() - t0) / reps
    print("  official env.run : %6.2f s" % official)
    print("  direct interpreter: %6.2f s   (%.0fx faster)" % (fast, official / fast))
    print("  -> %s rollouts/hour/core" % format(int(3600 / fast), ","))


if __name__ == "__main__":
    main()
