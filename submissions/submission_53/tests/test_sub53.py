import os
import tarfile

from kaggle_environments import make
from kaggle_environments.agent import get_last_callable

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_PY = os.path.join(ROOT, "dist", "main.py")
TAR_GZ = os.path.join(ROOT, "dist", "submission.tar.gz")


def test_packaging():
    with tarfile.open(TAR_GZ, "r:gz") as tar:
        assert sorted(tar.getnames()) == ["LICENSE.txt", "NOTICE.txt", "main.py"]
        packed = tar.extractfile("main.py").read()
    with open(MAIN_PY, "rb") as f:
        assert f.read() == packed
    # Kaggle runs the last callable; it must be the PX wrapper over the sub 50 stack.
    fn = get_last_callable(packed.decode("utf-8"))
    assert fn.__name__ == "agent"
    g = fn.__globals__
    assert "_PX_PARENT" in g and "_SUB39_REPORT" in g and "_HP_STATS" in g
    assert g["_PX_ITEMS"] == ("STRAWBERRY", "WOOL") and g["_PX_BEFORE_RIVAL"]


def test_kaggle_env_execution():
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 7}, debug=True)
    env.run([MAIN_PY, "starter"])
    f0, f1 = env.steps[-1]
    assert f0.status == "DONE", f0.status
    assert f1.status == "DONE", f1.status
    assert f0.reward > f1.reward


def _play(rival_path, seed):
    agent = get_last_callable(open(MAIN_PY, encoding="utf-8").read(), path=MAIN_PY)
    rival = get_last_callable(open(rival_path, encoding="utf-8").read(), path=rival_path)
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
    env.run([agent, rival])
    assert [s.status for s in env.steps[-1]] == ["DONE", "DONE"]
    return agent.telemetry


def test_gate_stays_off_against_a_mirror():
    rep = _play(MAIN_PY, 11)
    assert rep["px_errors"] == 0, rep
    assert rep["dumper_step"] == -1, rep  # a same-lineage rival is not a racer: pass the parent through


def test_gate_arms_against_cha22():
    cha22 = os.path.join(ROOT, "..", "..", "other_people", "cha22", "main.py")
    rep = _play(cha22, 8800001)
    assert rep["px_errors"] == 0, rep
    assert 0 < rep["dumper_step"] < 504, rep
