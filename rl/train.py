"""REINFORCE over the sale-lead horizon, on top of the V37 chassis.

Policy: tabular softmax, state = (rival-lead bucket, phase), one decision per day
(days 12-29). Actions: fixed horizons 4..24 or the reactive rule. Episodes are
live official-engine games against a pool weighted toward V37.

    python rl/train.py [iterations] [batch]
"""
import contextlib, importlib.util, io, json, math, os, random, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT = os.path.join(ROOT, "rl", "agent_rl.py")
OUT = os.path.join(ROOT, "rl", "policy.json")
LOG = os.path.join(ROOT, "rl", "train_log.jsonl")
POOL = [("v37", 6), ("w8", 1), ("w16", 1), ("w24", 1), ("react2", 1), ("twocoins", 1), ("frontier", 1)]
N_ACT = 8
EVAL_SEEDS = set([700, 800, 900, 1000, 1010, 1020, 1030, 1040, 1111, 2222, 3333, 4444,
                  5000, 5100, 5200, 5300, 5400, 5500, 5600, 5700, 5800, 5900,
                  6000, 6100, 6200, 6300, 6400, 6500])


def opp_path(name):
    return os.path.join(ROOT, "kaggle_logs", "_" + name, "main.py")


def episode(job):
    logits, opp, seed, seat, sample_seed = job
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        spec = importlib.util.spec_from_file_location("rl_%d_%d" % (seed, sample_seed), AGENT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m._KG_RL = {"logits": logits, "rng": random.Random(sample_seed) if sample_seed >= 0 else None, "traj": []}
        agents = [m.agent, opp_path(opp)] if seat == 0 else [opp_path(opp), m.agent]
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run(agents)
        f = env.steps[-1][0].observation.farms
    margin = f[seat]["money"] - f[1 - seat]["money"]
    return opp, seed, seat, margin, m._KG_RL["traj"]


def reward(margin):
    return math.tanh(margin / 3000.0) + (0.5 if margin > 0 else -0.5)


def main():
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    batch = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    lr = 0.5
    pol = json.load(open(OUT)) if os.path.exists(OUT) else {"logits": {}, "iter": 0}
    logits = pol["logits"]
    names = [n for n, w in POOL for _ in range(w)]
    rng = random.Random(12345 + pol["iter"])
    baseline = {}
    with ProcessPoolExecutor(max_workers=12) as ex:
        for it in range(pol["iter"], pol["iter"] + iters):
            t0 = time.time()
            jobs = []
            for b in range(batch):
                seed = rng.randrange(10000, 10**6)
                while seed in EVAL_SEEDS:
                    seed = rng.randrange(10000, 10**6)
                jobs.append((logits, rng.choice(names), seed, rng.randrange(2), rng.randrange(10**9)))
            res = list(ex.map(episode, jobs))
            grads = {}
            by_opp = {}
            for opp, seed, seat, margin, traj in res:
                r = reward(margin)
                by_opp.setdefault(opp, []).append(margin)
                adv = r - baseline.get(opp, 0.0)
                for state, a in traj:
                    lg = logits.get(state, [0.0] * N_ACT)
                    mx = max(lg); w = [math.exp(x - mx) for x in lg]; z = sum(w)
                    g = grads.setdefault(state, [0.0] * N_ACT)
                    for i in range(N_ACT):
                        g[i] += adv * ((1.0 if i == a else 0.0) - w[i] / z)
            for opp, ms in by_opp.items():
                mr = statistics.mean(reward(x) for x in ms)
                baseline[opp] = mr if opp not in baseline else 0.7 * baseline[opp] + 0.3 * mr
            for state, g in grads.items():
                lg = logits.setdefault(state, [0.0] * N_ACT)
                for i in range(N_ACT):
                    lg[i] += lr * g[i] / batch * 4
                    lg[i] = max(-8.0, min(8.0, lg[i]))
            pol["iter"] = it + 1
            json.dump(pol, open(OUT, "w"), indent=1)
            summary = {o: (round(statistics.mean(ms)), sum(x > 0 for x in ms), len(ms)) for o, ms in by_opp.items()}
            greedy = {s: [4, 6, 8, 10, 14, 18, 24, "R"][max(range(N_ACT), key=lambda i: lg[i])] for s, lg in sorted(logits.items())}
            line = {"iter": it + 1, "sec": round(time.time() - t0), "opp": summary, "greedy": greedy}
            open(LOG, "a").write(json.dumps(line) + "\n")
            print(json.dumps(line), flush=True)


if __name__ == "__main__":
    main()
