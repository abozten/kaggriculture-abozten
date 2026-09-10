"""Assemble a runnable candidate: one public chassis + our overlay.

Every chassis in this repo is a drop-in for the others, so a candidate is just a
directory holding `main.py` (our wrapper), `chassis_core.py` (the vendored public
agent) and the two overlay modules -- plus whatever data files that chassis reads
beside itself.

    python build_candidate.py                 # build all of them
    python build_candidate.py twocoins        # build one

The candidates land in `kaggle_logs/_cand_<chassis>/` so `eval_sub10.py` can duel
them against each other and against the unmodified chassis they sit on.
"""

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(ROOT, "kaggle_logs")

# chassis name -> (source dir, the file that is the agent, extra files it reads)
CHASSIS = {
    "v31": ("_ahmet", "main.py", ()),
    "frontier": ("_frontier", "main.py", ()),
    "econ": ("_econ", "main.py", ()),
    # The two-coins agent is split across modules; `router.py` is the whole
    # policy and reads `actions.json` from its own directory.
    "twocoins": ("_twocoins", "router.py", ("actions.json", "LICENSE.txt", "NOTICE.txt")),
}

OVERLAY = ("market_overlay.py", "market_predictor.py")


def build(name):
    source_dir, agent_file, extras = CHASSIS[name]
    source = os.path.join(LOGS, source_dir)
    target = os.path.join(LOGS, "_cand_" + name)
    if not os.path.isfile(os.path.join(source, agent_file)):
        raise SystemExit("missing chassis %s; run extract_public.py first" % source)
    os.makedirs(target, exist_ok=True)
    shutil.rmtree(os.path.join(target, "__pycache__"), ignore_errors=True)

    shutil.copyfile(os.path.join(source, agent_file),
                    os.path.join(target, "chassis_core.py"))
    for extra in extras:
        shutil.copyfile(os.path.join(source, extra), os.path.join(target, extra))
    for module in OVERLAY:
        shutil.copyfile(os.path.join(ROOT, "submissions", "submission_9", module)
                        if module == "market_overlay.py" else os.path.join(ROOT, module),
                        os.path.join(target, module))
    shutil.copyfile(os.path.join(ROOT, "overlay_main.py"),
                    os.path.join(target, "main.py"))
    return target


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(CHASSIS)
    for name in names:
        if name not in CHASSIS:
            raise SystemExit("unknown chassis %r; pick from %s" % (name, sorted(CHASSIS)))
        print("built %s" % build(name))
