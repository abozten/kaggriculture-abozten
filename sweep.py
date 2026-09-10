"""A/B the predictor blend, one child process per configuration.

`market_predictor` reads its weights from the environment at import time, and the
duel harness caches the module inside each worker process, so a configuration
cannot be changed mid-run. Each arm therefore gets its own child process.

Arms are scored against the whole field, not against a single reference. A
12-seed duel against submission 9 alone once put a signal $261 ahead that was in
fact costing $1,000 a seed against the field -- one opponent is not a sample.

    python sweep.py blend  [ref] [n]   # which supply signals earn their place
    python sweep.py window  [ref] [n]   # how far ahead to look
    python sweep.py horizon [ref] [n]   # the chassis' own sale_horizon setting
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# name -> environment overrides. "tape" is submission 9's shipped signal and the
# control every other arm has to beat.
BLENDS = {
    "tape          ": {"KG_W_TAPE": "1", "KG_W_FIELD": "0", "KG_W_FLOW": "0"},
    "tape+field 1.0": {"KG_W_TAPE": "1", "KG_W_FIELD": "1", "KG_W_FLOW": "0"},
    "tape+field 0.5": {"KG_W_TAPE": "1", "KG_W_FIELD": "0.5", "KG_W_FLOW": "0"},
    "tape+field .25": {"KG_W_TAPE": "1", "KG_W_FIELD": "0.25", "KG_W_FLOW": "0"},
    "tape+flow     ": {"KG_W_TAPE": "1", "KG_W_FIELD": "0", "KG_W_FLOW": "1"},
}

WINDOWS = {
    "window %2d  " % w: {"KG_W_TAPE": "1", "KG_W_FIELD": "0", "KG_W_FLOW": "0",
                         "KG_FRONTRUN_WINDOW": str(w)}
    for w in (2, 4, 8, 12, 24)
}

# The two-coins chassis exposes this as a documented setting; it ships 2.
HORIZONS = {
    "sale_horizon %d" % h: {"KG_SALE_HORIZON": str(h)}
    for h in (1, 2, 3)
}

SUMMARY = re.compile(r"^\s+\S+\s+OVERALL\s+(.*)$")


def run(cand, ref, seeds, overrides):
    env = dict(os.environ, PYTHONUNBUFFERED="1", **overrides)
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "eval_sub10.py"), "gauntlet", cand, str(seeds)],
        cwd=ROOT, env=env, capture_output=True, text=True)
    for line in out.stdout.splitlines():
        found = SUMMARY.match(line)
        if found:
            return found.group(1).strip()
    return "FAILED: " + (out.stdout or out.stderr).strip().splitlines()[-1][:120]


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "blend"
    ref = sys.argv[2] if len(sys.argv) > 2 else "twocoins"
    seeds = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    arms = {"blend": BLENDS, "window": WINDOWS, "horizon": HORIZONS}[which]
    cand = "c_twocoins"
    print("%s sweep: %s vs the field, %d seeds, both seats" % (which, cand, seeds))
    print("=" * 88)
    for name, overrides in arms.items():
        print("  %s %s" % (name, run(cand, ref, seeds, overrides)), flush=True)


if __name__ == "__main__":
    main()
