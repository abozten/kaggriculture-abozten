"""Do the tapes reproduce the episode they came from?

This is the gate on the whole tape-opponent idea. Replay both seats' tapes
against each other on the episode's own seed: if the final money lands on the
recorded rewards, the tape is a faithful stand-in for the agent and the engine
accepts recorded actions. If it does not, the field is worthless and nothing
downstream is worth building.
"""
import contextlib
import glob
import importlib.util
import io
import json
import os
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
LOGS = os.path.join(ROOT, "kaggle_logs")
SP = os.path.dirname(os.path.abspath(__file__))


def load(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.agent


def play(eid):
    meta = json.load(open(os.path.join(LOGS, "_tape_%s_0" % eid, "meta.json")))
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]
    cfg["episodeSteps"] = 721
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration=cfg, debug=False)
        pair = [load(os.path.join(LOGS, "_tape_%s_%d" % (eid, s), "main.py"), "T%d" % s)
                for s in (0, 1)]
        env.run(pair)
        farms = env.steps[-1][0].observation.farms
        statuses = [str(s.status) for s in env.steps[-1]]
    got = [farms[0]["money"], farms[1]["money"]]
    want = [meta["reward"], meta["opponent_reward"]]
    return eid, got, want, statuses


if __name__ == "__main__":
    eids = sorted({os.path.basename(p).split("_")[2]
                   for p in glob.glob(os.path.join(LOGS, "_tape_*_0"))})
    print("tape fidelity: both seats replayed on the episode's own seed\n")
    print("%-11s %10s %10s %8s | %10s %10s %8s | %s"
          % ("episode", "seat0 got", "recorded", "err%", "seat1 got", "recorded", "err%", "status"))
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1) as pool:
        for eid, got, want, statuses in pool.map(play, eids):
            errs = [100.0 * (g - w) / w if w else float("nan") for g, w in zip(got, want)]
            print("%-11s %10.0f %10.0f %+7.1f%% | %10.0f %10.0f %+7.1f%% | %s"
                  % (eid, got[0], want[0], errs[0], got[1], want[1], errs[1],
                     ",".join(statuses)))
