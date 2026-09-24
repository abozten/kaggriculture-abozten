"""Play local games and save full replays (gzip JSON) for offline forecaster work.

    python tools/save_replays.py OUTDIR A:B:SEED[,A:B:SEED...] [workers]
"""
import contextlib, gzip, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gauntlet


def one(job):
    out, spec = job
    a, b, seed = spec.split(":")
    path = os.path.join(out, f"{a}__{b}__{seed}.json.gz")
    if os.path.exists(path):
        return path
    from kaggle_environments import make
    gauntlet._CACHE.clear()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make("kaggriculture", configuration={"seed": int(seed), "episodeSteps": 720}, debug=False)
        env.run([gauntlet._agent(a), gauntlet._agent(b)])
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(env.toJSON(), f)
    return path


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    specs = sys.argv[2].split(",")
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 6) as ex:
        for p in ex.map(one, [(out, s) for s in specs]):
            print(p, flush=True)
