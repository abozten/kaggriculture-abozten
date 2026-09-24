"""Sub 52 gauntlet: sub 50's runner with sub 52 candidates registered.

    python tools/gauntlet52.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [workers] [seed_base]
"""
import glob, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "submission_50", "tools"))
import gauntlet  # noqa: E402

gauntlet.AGENTS["dsm_clone"] = "submissions/submission_dsm_clone/main.py"
for _p in glob.glob(os.path.join(HERE, "..", "build", "*", "main.py")):
    gauntlet.AGENTS[os.path.basename(os.path.dirname(_p))] = os.path.relpath(_p, gauntlet.ROOT).replace("\\", "/")

if __name__ == "__main__":
    gauntlet.main()
