"""Play candidates against the real ladder opponents submission 22 met.

The opponent seat is its recorded tape (open loop). Submission 22 replaying its own
episodes is the fidelity gate: it must land on the recorded margins, or the cell
says nothing about anyone else.

    python ladder_eval.py submission_22,submission_23,v38
"""
import contextlib, importlib.util, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

SP = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(SP)
ROOT = os.path.dirname(HARNESS)
sys.path.insert(0, SP)
sys.path.insert(0, HARNESS)
sys.path.insert(0, os.path.join(HARNESS, "common"))
from build_tape import build  # noqa: E402


OURS = "abozten"
CAND_PATH = {"v38": os.path.join(ROOT, "kaggle_logs", "_v38", "main.py"),
             "v37": os.path.join(ROOT, "kaggle_logs", "_v37", "main.py")}


def cand_path(name):
    if name.startswith("_"): return os.path.join(ROOT, "kaggle_logs", name, "main.py")
    return CAND_PATH.get(name) or os.path.join(ROOT, "submissions", name, "main.py")


def load(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m.agent


def play(job):
    cand, slug, meta = job
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp, mine = meta["seat"], 1 - meta["seat"]
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make
            env = make("kaggriculture", configuration=cfg, debug=False)
            pair = [None, None]
            pair[opp] = load(os.path.join(ROOT, "kaggle_logs", slug, "main.py"), "TAPE_" + slug)
            pair[mine] = load(cand_path(cand), "C_%s_%s" % (cand, slug))
            env.run(pair)
            f = env.steps[-1][0].observation.farms
        return cand, slug, meta, f[mine]["money"] - f[opp]["money"], None
    except Exception as exc:
        return cand, slug, meta, None, "%s: %s" % (type(exc).__name__, exc)


def main():
    cands = sys.argv[1].split(",")
    sel = json.load(open(os.path.join(SP, "sub22_selected.json")))
    cells = []
    for r in sel:
        p = os.path.join(SP, "dl", "episode-%d-replay.json" % r["episode"])
        rep = json.load(open(p, encoding="utf-8"))
        teams = rep["info"]["TeamNames"]
        seat = 1 - teams.index(OURS)
        slug, meta = build(p, seat, name="_ltape_%d" % r["episode"])
        meta["recorded_margin"] = r["margin"]
        cells.append((slug, meta))
    jobs = [(c, slug, meta) for c in cands for slug, meta in cells]
    res = {}
    with ProcessPoolExecutor(max_workers=12, max_tasks_per_child=1) as ex:
        for cand, slug, meta, margin, err in ex.map(play, jobs):
            res.setdefault(slug, {"meta": meta})[cand] = margin if err is None else err
    print("%-12s %-22s %9s  " % ("episode", "opponent", "recorded") + "".join("%14s" % c for c in cands))
    wins = {c: 0 for c in cands}; tot = {c: 0.0 for c in cands}
    for slug, meta in cells:
        row = res[slug]
        vals = []
        for c in cands:
            v = row.get(c)
            if isinstance(v, (int, float)):
                wins[c] += v > 0; tot[c] += v; vals.append("%+14.0f" % v)
            else:
                vals.append("%14s" % "ERR")
        print("%-12s %-22s %+9.0f  " % (meta["episode"], meta["team"].encode("ascii", "replace").decode()[:22],
                                        meta["recorded_margin"]) + "".join(vals))
    print("%-12s %-22s %9s  " % ("", "wins / mean", "") + "".join("%8d %+5.0f" % (wins[c], tot[c] / len(cells)) for c in cands))
    json.dump({s: {k: v for k, v in d.items() if k != "meta"} for s, d in res.items()},
              open(os.path.join(SP, "ladder_eval.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
