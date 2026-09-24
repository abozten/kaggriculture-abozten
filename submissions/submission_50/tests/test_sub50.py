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
    # Kaggle runs the last callable; it must be the Sub39 tail wrapper, not an inner layer.
    fn = get_last_callable(packed.decode("utf-8"))
    assert fn.__name__ == "agent"
    assert "_SUB39_REPORT" in fn.__globals__ and "_HP_STATS" in fn.__globals__


def test_kaggle_env_execution():
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 7}, debug=True)
    env.run([MAIN_PY, "starter"])
    f0, f1 = env.steps[-1]
    assert f0.status == "DONE", f0.status
    assert f1.status == "DONE", f1.status
    assert f0.reward > f1.reward
