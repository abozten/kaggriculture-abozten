import os
import tarfile
import pytest
from kaggle_environments import make

DIST_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dist")
MAIN_PY = os.path.join(DIST_DIR, "main.py")
TAR_GZ = os.path.join(DIST_DIR, "submission.tar.gz")


def test_packaging():
    assert os.path.exists(MAIN_PY), "main.py missing from dist/"
    assert os.path.exists(TAR_GZ), "submission.tar.gz missing from dist/"

    # Check tar archive contents
    with tarfile.open(TAR_GZ, "r:gz") as tar:
        names = tar.getnames()
        assert "main.py" in names, "main.py must be at the root of tar.gz"

    # Check last callable is strictly agent
    with open(MAIN_PY, "r", encoding="utf-8") as f:
        code = f.read()

    ns = {}
    exec(code, ns)
    callables = [k for k, v in ns.items() if callable(v)]
    assert len(callables) > 0, "No callables found in main.py"
    assert callables[-1] == "agent", f"Last callable must be 'agent', got '{callables[-1]}'"


def test_kaggle_env_execution():
    env = make("kaggriculture", configuration={"episodeSteps": 720}, debug=True)
    env.run([MAIN_PY, "starter"])
    f0, f1 = env.steps[-1][0], env.steps[-1][1]

    assert f0.status == "DONE", f"Player 0 failed with status {f0.status}: {f0.error}"
    assert f1.status == "DONE", f"Player 1 failed with status {f1.status}: {f1.error}"
    assert f0.reward > 10000, f"Player 0 reward unusually low: {f0.reward}"
    print(f"Sub 49 reward vs starter: {f0.reward}")

