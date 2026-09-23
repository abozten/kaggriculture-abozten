"""Compare development and packed actions through a complete live game."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import time
from official_check import AGENTS, HERE, load

sys.path.insert(0, str(HERE / "src"))
from kaggriculture import agent as development
from kaggriculture.layers import sub40c

with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    from kaggle_environments import make
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 745100})
packed = load(AGENTS["sub46"], "parity_packed")
opponent = load(AGENTS["v54"], "parity_opponent")
max_seconds = 0
for step in range(719):
    observations = []
    for player in (0, 1):
        obs = copy.deepcopy(env.state[player].observation)
        for key in ("farms", "market", "town", "day", "hour"):
            obs[key] = copy.deepcopy(env.state[0].observation[key])
        obs["step"] = step
        observations.append(obs)
    start = time.perf_counter()
    action = packed(copy.deepcopy(observations[0]))
    max_seconds = max(max_seconds, time.perf_counter() - start)
    dev_action = development(copy.deepcopy(observations[0]))
    assert action == dev_action, f"action mismatch at {step}: packed={action} dev={dev_action}"
    chosen = [action, opponent(observations[1])]
    for player in (0, 1):
        env.state[player].action = chosen[player]
        env.state[player].observation.step = step
    env.state = env.interpreter(env.state, env)
assert env.done
assert packed.__globals__["_SUB40C_REPORT"]["mpc_errors"] == sub40c._SUB40C_REPORT["mpc_errors"] == 0
for name in ("legacy/sub39_runtime.py", "layers/sub40c.py", "payloads/r108.b85", "payloads/v92_p.b85"):
    relative = Path("src/kaggriculture") / name
    assert (HERE / relative).read_bytes() == (HERE.parent / "submission_44" / relative).read_bytes(), name
result = dict(
    turns=719,
    action_mismatches=0,
    mpc_errors=0,
    frozen_files_unchanged=True,
    artifact_sha256=hashlib.sha256(AGENTS["sub46"].read_bytes()).hexdigest(),
    money=[farm["money"] for farm in env.state[0].observation.farms],
    max_agent_seconds=max_seconds,
)
(HERE / "parity.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))

