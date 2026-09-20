"""Replay candidates against recorded ladder opponents (open-loop tapes) on the episode's seed.

    python tape_eval.py name=path[,name=path...] replay.json[,replay.json...]

A candidate path is a main.py. Environment variables for a candidate can be given as
name=path?VAR=1&VAR2=x. The first candidate should be the submission that played the
episodes: it must land near the recorded margin (fidelity gate).
"""
import contextlib, importlib.util, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

SP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(SP))
sys.path.insert(0, SP)
from build_tape import build  # noqa: E402

OURS = "abozten"


def load(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m.agent


def play(job):
    name, spec, slug, meta = job
    path, _, q = spec.partition("?")
    for k in [k for k in os.environ if k.startswith("KG_")]:
        del os.environ[k]   # pool workers are reused: never inherit a previous job's knobs
    for kv in filter(None, q.split("&")):
        k, _, v = kv.partition("="); os.environ[k] = v
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]; cfg["episodeSteps"] = 721
    opp, mine = meta["seat"], 1 - meta["seat"]
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make
            env = make("kaggriculture", configuration=cfg, debug=False)
            pair = [None, None]
            pair[opp] = load(os.path.join(ROOT, "kaggle_logs", slug, "main.py"), "TAPE_" + slug)
            pair[mine] = load(path, "C_%s_%s" % (name, slug))
            env.run(pair)
            f = env.steps[-1][0].observation.farms
        return name, slug, f[mine]["money"] - f[opp]["money"], None
    except Exception as exc:
        return name, slug, None, "%s: %s" % (type(exc).__name__, exc)


def main():
    cands = [c.split("=", 1) for c in sys.argv[1].split(",")]
    cells = []
    for p in sys.argv[2].split(","):
        rep = json.load(open(p, encoding="utf-8"))
        teams = rep["info"]["TeamNames"]; us = teams.index(OURS)
        f = rep["steps"][-1][0]["observation"]["farms"]
        slug, meta = build(p, 1 - us, name="_ltape_%s" % rep["info"]["EpisodeId"])
        meta["recorded_margin"] = f[us]["money"] - f[1 - us]["money"]
        cells.append((slug, meta))
    jobs = [(n, s, slug, meta) for n, s in cands for slug, meta in cells]
    res = {}
    with ProcessPoolExecutor(max_workers=min(12, len(jobs))) as ex:
        for name, slug, margin, err in ex.map(play, jobs):
            res.setdefault(slug, {})[name] = margin if err is None else err
    names = [n for n, _ in cands]
    print("%-12s %-18s %9s " % ("episode", "opponent", "recorded") + "".join("%12s" % n[:11] for n in names))
    tot = {n: [0, 0.0] for n in names}
    for slug, meta in cells:
        vals = []
        for n in names:
            v = res[slug].get(n)
            if isinstance(v, (int, float)):
                tot[n][0] += v > 0; tot[n][1] += v; vals.append("%+12.0f" % v)
            else:
                vals.append("%12s" % "ERR"); print("   ", n, slug, v)
        print("%-12s %-18s %+9.0f " % (meta["episode"], meta["team"].encode("ascii", "replace").decode()[:18],
                                       meta["recorded_margin"]) + "".join(vals))
    print("%-12s %-18s %9s " % ("", "wins / mean", "") + "".join("%5d %+6.0f" % (w, t / len(cells)) for w, t in tot.values()))
    out = os.environ.get("TAPE_EVAL_OUT")
    if out: json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
