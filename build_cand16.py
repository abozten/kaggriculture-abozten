"""Pair submission 16's overlay with each public chassis, holding the overlay fixed.

The leaderboard says the chassis, not the overlay, is where the last 160 Elo
went. Submissions 9, 10 and 11 shipped a byte-identical overlay
(`market_overlay.py` 475368a76fe0) on three different chassis and scored 2700.5,
2777.6 and 2723.1; submission 12 swapped in a "fused" chassis (59ac6bc3bbd8) and
every submission since has scored below all three, bottoming at 2614.

Leaderboard scores conflate the two, though, because submissions 13 and 14 also
changed the overlay. This builds `<chassis> + submission 16's overlay` for each
chassis so the chassis can be A/B'd with everything else held constant.

    python build_cand16.py            # build all
    python build_cand16.py twocoins   # build one
"""

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(ROOT, "kaggle_logs")
SRC = os.path.join(ROOT, "submissions", "submission_16")

# chassis name -> (source dir, the file that is the agent, extra files it reads)
CHASSIS = {
    "v31": ("_ahmet", "main.py", ()),
    "frontier": ("_frontier", "main.py", ()),
    "econ": ("_econ", "main.py", ()),
    # The two-coins agent is split across modules; `router.py` is the whole
    # policy and reads `actions.json` from its own directory.
    "twocoins": ("_twocoins", "router.py", ("actions.json", "LICENSE.txt", "NOTICE.txt")),
    # The chassis submissions 12-16 actually ship, as the control.
    "fused": (os.path.join("..", "submissions", "submission_14"), "chassis_core.py", ()),
}

OVERLAY = ("main.py", "market_overlay.py", "market_predictor.py")


def build(name):
    source_dir, agent_file, extras = CHASSIS[name]
    source = os.path.join(LOGS, source_dir)
    target = os.path.join(LOGS, "_c16_" + name)
    agent_path = os.path.join(source, agent_file)
    if not os.path.isfile(agent_path):
        raise SystemExit("missing chassis %s; run extract_public.py first" % agent_path)
    os.makedirs(target, exist_ok=True)
    shutil.rmtree(os.path.join(target, "__pycache__"), ignore_errors=True)

    shutil.copyfile(agent_path, os.path.join(target, "chassis_core.py"))
    for extra in extras:
        shutil.copyfile(os.path.join(source, extra), os.path.join(target, extra))
    for module in OVERLAY:
        shutil.copyfile(os.path.join(SRC, module), os.path.join(target, module))
    return target


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(CHASSIS)
    for name in names:
        if name not in CHASSIS:
            raise SystemExit("unknown chassis %r; pick from %s" % (name, sorted(CHASSIS)))
        print("built %s" % build(name))
