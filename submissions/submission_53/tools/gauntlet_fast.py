"""Fast external gauntlet: same jobs/output as gauntlet.py, run on the bare official interpreter.

    python tools/gauntlet_fast.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [workers] [seed_base]
    python tools/gauntlet_fast.py --jobs JOBS.json OUT.jsonl [workers]   # explicit [a, b, seed] list
    python tools/gauntlet_fast.py --parity REF.jsonl [N]   # replay N games of REF, require equal money

kaggle_environments' env.run spends ~3/4 of a game on schema validation, state copies and
per-step snapshots (sub 53 profile: 28 s/game, agents 7 s). This keeps the engine's own
`interpreter` (exact rules) via fastsim.rollout's setup, and gives each agent a private
deep copy (pickle round-trip) of its observation, as the framework does, so layers that mutate it stay isolated.
"""
import json, os, pickle, sys, time, traceback, contextlib, io
from concurrent.futures import ProcessPoolExecutor, as_completed

# one BLAS thread per worker: OpenBLAS threading makes the clones' small matmuls 2.5x slower (sub 67 conv3 8.9 -> 3.6 ms)
# and oversubscribes the CPU when several workers run. Set before numpy loads; spawned workers inherit it.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gauntlet  # noqa: E402  (agent registry)

sys.path.insert(0, gauntlet.ROOT)

_CODE = {}


def _agent(name):
    """kaggle get_last_callable, but each 1 MB source is compiled once per worker; every
    call still execs into a fresh namespace, so no module state leaks between games."""
    if name not in _CODE:
        p = os.path.join(gauntlet.ROOT, gauntlet.AGENTS[name])
        _CODE[name] = compile(open(p, encoding="utf-8").read(), p, "exec")
    env = {}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(_CODE[name], env)
    return [v for v in env.values() if callable(v)][-1]


def rollout(agents, seed, episode_steps=720):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    state, env = fastsim.new_state(seed, episode_steps)
    d10 = None
    for step in range(1, episode_steps):
        for i, s in enumerate(state):
            # a deep, private copy per agent (as the framework's deepcopy), ~4x cheaper
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
            s.action = agents[i](obs)
        K.interpreter(state, env)
        state[0].observation.step = step
        if step == 240:
            d10 = [state[0].observation.farms[i]["money"] for i in (0, 1)]
        if all(s.status != "ACTIVE" for s in state):
            env.done = True
            break
    o = state[0].observation
    return [o.farms[0]["money"], o.farms[1]["money"]], d10, list(o.town["unlocked_shops"])


def play(job):
    a, b, seed = job
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            m, d10, shops = rollout([_agent(a), _agent(b)], seed)  # fresh module state per game
        return dict(a=a, b=b, seed=seed, m=m, status=["DONE", "DONE"], d10=d10, shops=shops,
                    secs=round(time.time() - t0, 1), fast=1)
    except Exception:
        return dict(a=a, b=b, seed=seed, error=traceback.format_exc()[-800:])


def parity(ref, n):
    rows = [json.loads(l) for l in open(ref)][:n]
    ok = 0
    with ProcessPoolExecutor(min(11, len(rows))) as ex:
        for r, g in zip(rows, ex.map(play, [(r["a"], r["b"], r["seed"]) for r in rows])):
            same = g.get("m") == r["m"]
            ok += same
            print(f"{r['a']} v {r['b']} {r['seed']}  official {r['m']}  fast {g.get('m', g.get('error', '')[-200:])}  {g.get('secs')}s  {'OK' if same else 'MISMATCH'}", flush=True)
    print(f"parity {ok}/{len(rows)}")
    return ok == len(rows)


def main():
    if sys.argv[1] == "--parity":
        sys.exit(0 if parity(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 11) else 1)
    if sys.argv[1] == "--jobs":   # explicit [[a, b, seed], ...] list, e.g. tools/ladder_bench.py
        out, jobs = sys.argv[3], [tuple(j) for j in json.load(open(sys.argv[2]))]
        workers = int(sys.argv[4]) if len(sys.argv) > 4 else 11
    else:
        out, cands, opps, n = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","), int(sys.argv[4])
        workers = int(sys.argv[5]) if len(sys.argv) > 5 else 11
        base = int(sys.argv[6]) if len(sys.argv) > 6 else 424243
        seeds = [base + 104729 * i for i in range(n)]
        jobs = [(c, o, s) for c in cands for o in opps for s in seeds] + [(o, c, s) for c in cands for o in opps for s in seeds]
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line)
            if "error" not in r:
                done.add((r["a"], r["b"], r["seed"]))
    jobs = [j for j in jobs if j not in done]
    log = open(out.replace(".jsonl", ".log"), "a", buffering=1)
    log.write(f"{time.ctime()} start {len(jobs)} jobs ({len(done)} already done), {workers} workers (fast)\n")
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
