"""External gauntlet: our candidates vs the strongest public agents, both seats, paired seeds.

    python tools/gauntlet.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [workers] [seed_base]
    python tools/score.py CAND1,CAND2 OUT.jsonl   # win/margin table per external opponent

Never select a candidate on duels against our own lineage alone: since sub 39 that
hid a -$150..-$967/game deficit to the public field (sub 50 README).
Resumable (skips jobs already in OUT.jsonl); progress log at OUT.log.
"""
import json, os, sys, time, traceback, contextlib, io
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
AGENTS = {
    "sub39": "submissions/submission_39/main.py",
    "sub40": "submissions/submission_40/dist/main.py",
    "sub47": "submissions/submission_47/main.py",
    "sub48": "submissions/submission_48/dist/main.py",
    "sub49": "submissions/submission_49/dist/main.py",
    "sub50": "submissions/submission_50/dist/main.py",
    "hs": "submissions/submission_50/build/hs/main.py",
    "hs39": "submissions/submission_50/build/hs39/main.py",
    "hs39np": "submissions/submission_50/build/hs39np/main.py",
    "v57": "other_people/v57/main.py",
    "v50": "other_people/v50/main.py",
    "ahmetberat": "other_people/ahmetberat/main.py",
    "fsv2": "other_people/farming_score_v2/main.py",
    "v54": "other_people/v54/main.py",
    "pipe16": "other_people/pipe16/main.py",
    "pop_robust": "other_people/pop_robust/main.py",
    "herd_safe": "other_people/herd_safe_v3/main.py",  # extracted from herd-safe-v3 notebook cell 3
    "wonderful": "other_people/a_wonderful_life_main.py",
    "cha22": "other_people/cha22/main.py",
    # public notebooks pulled 2026-09-25 (kernel outputs)
    "harvest_ledger": "other_people/harvest_ledger/main.py",
    "shepherds": "other_people/shepherds/main.py",
    "evgen": "other_people/evgen/main.py",
    "v9_4": "other_people/v9_4/main.py",
    "hybrid59": "other_people/hybrid59/main.py",
    "sub50": "submissions/submission_50/dist/main.py",
}
# sub 53 candidates: every build/<name>/main.py is registered as <name>
_B = os.path.join(ROOT, "submissions", "submission_53", "build")
if os.path.isdir(_B):
    for _n in os.listdir(_B):
        if os.path.exists(os.path.join(_B, _n, "main.py")):
            AGENTS[_n] = "submissions/submission_53/build/%s/main.py" % _n
# sub 57 candidates: submission_57/build/<name>/main.py is registered as <name>
_B57 = os.path.join(ROOT, "submissions", "submission_57", "build")
if os.path.isdir(_B57):
    for _n in os.listdir(_B57):
        if os.path.exists(os.path.join(_B57, _n, "main.py")):
            AGENTS[_n] = "submissions/submission_57/build/%s/main.py" % _n
# sub 58 router variants: submission_58/build/<name>/main.py is registered as <name>
_B58 = os.path.join(ROOT, "submissions", "submission_58", "build")
if os.path.isdir(_B58):
    for _n in os.listdir(_B58):
        if os.path.exists(os.path.join(_B58, _n, "main.py")):
            AGENTS[_n] = "submissions/submission_58/build/%s/main.py" % _n
# sub 59 candidates: submission_59/build/<name>/main.py is registered as <name>
_B59 = os.path.join(ROOT, "submissions", "submission_59", "build")
if os.path.isdir(_B59):
    for _n in os.listdir(_B59):
        if os.path.exists(os.path.join(_B59, _n, "main.py")):
            AGENTS[_n] = "submissions/submission_59/build/%s/main.py" % _n
# sub 52 builds (sub 58-lineage stacks): submission_52/build/<name>/main.py is registered as s52_<name>
_B52 = os.path.join(ROOT, "submissions", "submission_52", "build")
if os.path.isdir(_B52):
    for _n in os.listdir(_B52):
        if os.path.exists(os.path.join(_B52, _n, "main.py")):
            AGENTS["s52_" + _n] = "submissions/submission_52/build/%s/main.py" % _n
# sub 67 DSM behavioural-clone builds: submission_67/build/<name>/main.py is registered as s67_<name>
_B67 = os.path.join(ROOT, "submissions", "submission_67", "build")
if os.path.isdir(_B67):
    for _n in os.listdir(_B67):
        if os.path.exists(os.path.join(_B67, _n, "main.py")):
            AGENTS["s67_" + _n] = "submissions/submission_67/build/%s/main.py" % _n
# public notebooks pulled 2026-09-27: other_people/new0927/<dir>/main.py as n27_<first word>
_N27 = os.path.join(ROOT, "other_people", "new0927")
if os.path.isdir(_N27):
    for _n in os.listdir(_N27):
        if os.path.exists(os.path.join(_N27, _n, "main.py")):
            AGENTS["n27_" + _n.replace("kaggriculture-", "").split("-")[0]] = "other_people/new0927/%s/main.py" % _n
_CACHE = {}


def _agent(name):
    if name not in _CACHE:
        from kaggle_environments.agent import get_last_callable
        p = os.path.join(ROOT, AGENTS[name])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            _CACHE[name] = get_last_callable(open(p, encoding="utf-8").read(), path=p)
    return _CACHE[name]


def play(job):
    a, b, seed = job
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make
            # fresh module state per game: reload agents (they keep module-level state per seat)
            _CACHE.clear()
            env = make("kaggriculture", configuration={"seed": seed, "episodeSteps": 720}, debug=False)
            env.run([_agent(a), _agent(b)])
        st = env.steps
        f = st[-1][0].observation.farms
        return dict(a=a, b=b, seed=seed, m=[f[0]["money"], f[1]["money"]],
                    status=[st[-1][i].status for i in (0, 1)],
                    d10=[st[240][0].observation.farms[i]["money"] for i in (0, 1)],
                    shops=list(st[-1][0].observation.town["unlocked_shops"]), secs=round(time.time() - t0, 1))
    except Exception:
        return dict(a=a, b=b, seed=seed, error=traceback.format_exc()[-800:])


def main():
    out, cands, opps, n = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","), int(sys.argv[4])
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 11
    base = int(sys.argv[6]) if len(sys.argv) > 6 else 424243
    seeds = [base + 104729 * i for i in range(n)]
    jobs = [(c, o, s) for c in cands for o in opps for s in seeds] + [(o, c, s) for c in cands for o in opps for s in seeds]
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line)
            if "error" not in r: done.add((r["a"], r["b"], r["seed"]))
    jobs = [j for j in jobs if j not in done]
    log = open(out.replace(".jsonl", ".log"), "a", buffering=1)
    log.write(f"{time.ctime()} start {len(jobs)} jobs ({len(done)} already done), {workers} workers\n")
    t0 = time.time(); k = 0; errs = 0
    with ProcessPoolExecutor(max_workers=workers) as ex, open(out, "a", buffering=1) as fo:
        futs = [ex.submit(play, j) for j in jobs]
        for fu in as_completed(futs):
            r = fu.result(); k += 1; errs += "error" in r
            fo.write(json.dumps(r) + "\n")
            el = time.time() - t0
            log.write(f"{time.ctime()} {k}/{len(jobs)} errors={errs} rate={k/el*60:.1f}/min eta={(len(jobs)-k)/(k/el)/60:.1f}min last={r['a']} v {r['b']} {r.get('m', r.get('error','')[-120:])}\n")
    log.write(f"{time.ctime()} done\n")


if __name__ == "__main__":
    main()
