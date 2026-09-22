"""Development modules and Kaggle bundle must choose the same game actions."""

import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_full_season_actions_match():
    kaggle = pytest.importorskip("kaggle_environments")
    subprocess.run([sys.executable, str(ROOT / "tools/pack_kaggle.py")], check=True)
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from kaggriculture import agent as modular
    finally:
        sys.path.pop(0)
    spec = importlib.util.spec_from_file_location("submission_40_r_game_bundle", ROOT / "dist/main.py")
    packed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(packed)

    env = kaggle.make("kaggriculture", configuration={"episodeSteps": 720}, debug=True)
    states = env.reset()
    turns = 0
    passive = {"farmer": ["PASS"], "hands": [], "market": []}
    while states[0]["status"] == "ACTIVE":
        observation = states[0]["observation"]
        action = modular(observation)
        assert action == packed.agent(observation), f"action mismatch on turn {turns}"
        states = env.step([action, passive])
        turns += 1
    assert turns >= 700
    assert modular.telemetry["mpc_errors"] == 0
    assert packed.agent.telemetry["mpc_errors"] == 0
