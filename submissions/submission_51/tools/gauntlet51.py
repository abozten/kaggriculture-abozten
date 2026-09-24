"""Sub 51 gauntlet: sub 50's runner with sub 51 variants registered.

    python tools/gauntlet51.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [workers] [seed_base]
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "submission_50", "tools"))
import gauntlet  # noqa: E402
from variants import VARIANTS  # noqa: E402

for _n in VARIANTS:
    gauntlet.AGENTS[_n] = "submissions/submission_51/build/%s/main.py" % _n

if __name__ == "__main__":
    gauntlet.main()
