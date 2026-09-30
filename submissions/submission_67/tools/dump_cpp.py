"""Build Sub 67 replay tensors with the local C++ engine bridge.

Usage: S67_DATA=data5 S67_TEAMS=1 S67_NSTYLE=32 S67_RELABEL=1 [S67_PROCS=8] [S67_SETTLE=120] python tools/dump_cpp.py
The output format and index metadata match tools/dump.py; completed NPZs are
skipped so interrupted builds can resume.
"""
import glob
import gzip
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
S67 = Path(__file__).resolve().parents[1]
OUT = S67 / os.environ.get("S67_DATA", "data5")
RELABEL = bool(int(os.environ.get("S67_RELABEL", "0")))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(S67 / "src"))
sys.path.insert(0, str(S67 / "tools"))
sys.path.insert(0, str(ROOT / "submissions" / "submission_40_r" / "tools"))

import feat as F  # noqa: E402
from cpp_bridge import CppGame  # noqa: E402
from dump import KNOWN, plan_dsm, plan_teams  # noqa: E402

TAPES = ROOT / "scratch" / "dsm_bc" / "tapes"
TEAM_TAPES = ROOT / "scratch" / "top_bc" / "tapes"


def run(path, subs, top):
    tape = json.load(gzip.open(path, "rt", encoding="utf-8"))
    plan = dict(plan_teams(tape, top) if top else plan_dsm(tape, subs))
    todo = [s for s in plan if not (OUT / f"{tape['ep']}_{s}.npz").exists()]
    if not todo:
        return []

    game = CppGame(tape["seed"])
    acts = tape["actions"]
    rec = {s: dict(grid=[], glob=[], mlab=[], ut=[], units=[], ulab=[]) for s in todo}
    nfix = {s: 0 for s in todo}
    for t in range(1, len(acts)):
        for s in todo:
            grid, g, units = game.encode_features(s, plan[s])
            action = acts[t][s] or {}
            row = len(rec[s]["grid"])
            r = rec[s]
            r["grid"].append(grid)
            r["glob"].append(g.astype(np.float16))
            r["mlab"].append(F.market_labels(action.get("market")))
            unit_actions = [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])
            dead = game.noops(s, action) if RELABEL else []
            for u in range(len(units)):
                command = unit_actions[u] if u < len(unit_actions) else ["PASS"]
                if u < len(dead) and dead[u]:
                    command = ["PASS"]
                    nfix[s] += 1
                r["ut"].append(row)
                r["units"].append(units[u])
                r["ulab"].append(F.unit_token(command))
        game.step(acts[t][0] or {}, acts[t][1] or {})

    money = [game.money(i) for i in (0, 1)]
    expected = tape["money"]
    ok = all(abs(float(a) - float(b)) < 1e-9 for a, b in zip(money, expected))
    result = []
    for s in todo:
        r = rec[s]
        meta = dict(ep=tape["ep"], seat=s,
                    sub=tape.get("sub") or tape.get("subs", {}).get(str(s)),
                    style=plan[s], seed=tape["seed"], ok=ok, money=money,
                    rec=expected, win=expected[s] > expected[1 - s],
                    turns=len(r["grid"]), units=len(r["ut"]),
                    names=tape.get("names"), relabeled=nfix[s])
        if ok:
            np.savez_compressed(OUT / f"{tape['ep']}_{s}.npz",
                                grid=np.stack(r["grid"]), glob=np.stack(r["glob"]),
                                mlab=np.stack(r["mlab"]), ut=np.array(r["ut"], np.int32),
                                units=np.stack(r["units"]).astype(np.int16),
                                ulab=np.array(r["ulab"], np.int8))
        result.append(meta)
    game.close()
    return result


def _run_job(job):
    path, sublist, teamlist = job
    try:
        return run(path, sublist, teamlist)
    except Exception as ex:
        print("ERROR", Path(path).name, repr(ex), flush=True)
        raise


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = sorted(glob.glob(str(TAPES / "*.json.gz")))
    top = None
    if os.environ.get("S67_TEAMS"):
        top = json.load(open(ROOT / "scratch" / "top_bc" / "top_subs.json", encoding="utf-8"))
        paths += sorted(glob.glob(str(TEAM_TAPES / "*.json.gz")))
    # S67_SETTLE: skip tapes written in the last N seconds (pull_top.py writes them in place while pulling)
    settle = float(os.environ.get("S67_SETTLE", "0"))
    paths = sorted(p for p in set(paths) if time.time() - os.path.getmtime(p) > settle)
    subs = sorted(set(KNOWN) | {
        json.load(gzip.open(p, "rt", encoding="utf-8")).get("sub")
        for p in paths if "dsm_bc" in p
    })
    json.dump(subs, open(OUT / "styles.json", "w", encoding="utf-8"))
    jobs = [(p, subs, top) for p in paths]
    start = time.time()
    count = {"ok": 0, "bad": 0, "rows": 0}
    procs = int(os.environ.get("S67_PROCS", "1"))
    pool = ProcessPoolExecutor(procs) if procs > 1 else None
    results = pool.map(_run_job, jobs, chunksize=4) if pool else map(_run_job, jobs)
    with open(OUT / "index.jsonl", "a", encoding="utf-8") as index:
        for i, rows in enumerate(results, 1):
            for row in rows:
                index.write(json.dumps(row, ensure_ascii=False) + "\n")
                index.flush()
                count["rows"] += 1
                count["ok"] += int(row["ok"])
                count["bad"] += int(not row["ok"])
            if i % 25 == 0:
                print(i, "/", len(jobs), "%.1fs" % (time.time() - start), count, flush=True)
    if pool:
        pool.shutdown()
    print("DONE", count, "elapsed=%.1fs" % (time.time() - start), flush=True)


if __name__ == "__main__":
    main()
