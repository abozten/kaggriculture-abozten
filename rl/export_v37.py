"""Record V37-vs-V37 episodes and V37's route tapes for the C++ RL simulator.

    python rl/export_v37.py tapes              # rl/tapes.txt (13 route schedules)
    python rl/export_v37.py traces N [offset]  # rl/traces/v37_<seed>.txt
    python rl/export_v37.py truth N PAIRS      # rl/truth.json, Python margins for the fidelity gate

Seeds are drawn from TRAIN_SEEDS, which never overlaps the 28 evaluation seeds.
"""
import contextlib, importlib.util, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "fastsim_cpp"))
import export_trace as X  # noqa: E402  (encoders whose enums match sim.hpp)

V37 = os.path.join(ROOT, "kaggle_logs", os.environ.get("RL_BASE", "_v37"), "main.py")
SUFFIX = os.environ.get("RL_SUFFIX", "")
TRAIN_SEEDS = [100003 + 7919 * i for i in range(400)]
PRODUCTS = X.ITEMS[:9]


def load(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tapes():
    m = load(V37, "tapes_v37")
    lines = []
    for rid, tape in sorted(m._IMPL.chassis.routes.items()):
        lines.append("ROUTE %d %d" % (rid, len(tape)))
        for step in tape:
            sell = [0] * 9; pick = 0; buy = 0
            for o in step.get("market", []) or []:
                if len(o) >= 3 and o[1] in PRODUCTS:
                    i = PRODUCTS.index(o[1])
                    if o[0] == "SELL": sell[i] += max(0, int(o[2]))
                    elif o[0] == "BUY_PRODUCT": buy |= 1 << i
            for c in [step.get("farmer") or ["PASS"]] + list(step.get("hands") or []):
                if len(c) > 1 and c[0] == "PICKUP" and c[1] in PRODUCTS:
                    pick |= 1 << PRODUCTS.index(c[1])
            lines.append(" ".join(map(str, sell + [pick, buy])))
    open(os.path.join(ROOT, "rl", "tapes%s.txt" % SUFFIX), "w").write("\n".join(lines) + "\n")
    print("wrote %d routes" % len(m._IMPL.chassis.routes))


def trace(seed):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        m = load(V37, "tr_%d" % seed)
        routes = [None, None]

        def wrap(obs, cfg=None):
            act = m.agent(obs, cfg)
            if obs["step"] == 640:
                routes[obs["player"]] = m._IMPL.chassis.players[obs["player"]]["route"]
            return act
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([wrap, wrap])
    cfg = env.configuration
    conf = [cfg["episodeSteps"], cfg["boardSize"], cfg["startingMoney"], cfg["maxMarketOrdersPerTurn"],
            cfg["turnsPerDay"], cfg["shedCapacity"], cfg["weedSpawnChance"], cfg["townShopUnlockInterval"],
            cfg["townShopSellInterval"], cfg["townCenterSellInterval"], cfg["farmHandCostMult"]]
    n = len(env.steps) - 1
    lines = ["%d %d" % (seed, n), "CONFIG " + " ".join(map(str, conf))]
    for t in range(n):
        for seat in (0, 1):
            act = env.steps[t + 1][seat].action or {}
            units = [act.get("farmer") or ["PASS"]] + list(act.get("hands") or [])
            orders = list(act.get("market") or [])
            parts = [str(len(units)), str(len(orders))]
            for u in units: parts += map(str, X.enc_unit(u))
            for o in orders: parts += map(str, X.enc_order(o))
            lines.append(" ".join(parts))
    lines.append("TRUTH")
    for s in env.steps:
        f = s[0].observation.farms
        lines.append(" ".join(["%.0f" % f[0]["money"], "%.0f" % f[1]["money"]] +
                              [str(int(v)) for v in s[0].observation.market["inventory"].values()]))
    lines.append("ROUTES %d %d" % tuple(routes))
    open(os.path.join(ROOT, "rl", "traces" + SUFFIX, "v37_%d.txt" % seed), "w").write("\n".join(lines) + "\n")
    return seed, routes, f[0]["money"], f[1]["money"]


OPP_PATH = {"submission_16": os.path.join(ROOT, "submissions", "submission_16", "main.py")}


def opp_path(name):
    return OPP_PATH.get(name) or os.path.join(ROOT, "kaggle_logs", "_" + name, "main.py")


def xtrace(job):
    """V37 (seat `seat`) against a non-V37 opponent whose actions will be replayed verbatim."""
    opp, seed, seat = job
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        m = load(V37, "xv_%s_%d_%d" % (opp, seed, seat))
        route = [None]

        def wrap(obs, cfg=None):
            act = m.agent(obs, cfg)
            if obs["step"] == 640:
                route[0] = m._IMPL.chassis.players[obs["player"]]["route"]
            return act
        o = load(opp_path(opp), "xo_%s_%d_%d" % (opp, seed, seat)).agent
        agents = [wrap, o] if seat == 0 else [o, wrap]
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run(agents)
    routes = [-1, -1]; routes[seat] = route[0]
    path = os.path.join(ROOT, "rl", "xtraces" + SUFFIX, "x_%s_%d_%d.txt" % (opp, seed, seat))
    _write(env, seed, routes, path)
    f = env.steps[-1][0].observation.farms
    return opp, seed, seat, f[seat]["money"] - f[1 - seat]["money"]


def _write(env, seed, routes, path):
    cfg = env.configuration
    conf = [cfg["episodeSteps"], cfg["boardSize"], cfg["startingMoney"], cfg["maxMarketOrdersPerTurn"],
            cfg["turnsPerDay"], cfg["shedCapacity"], cfg["weedSpawnChance"], cfg["townShopUnlockInterval"],
            cfg["townShopSellInterval"], cfg["townCenterSellInterval"], cfg["farmHandCostMult"]]
    n = len(env.steps) - 1
    lines = ["%d %d" % (seed, n), "CONFIG " + " ".join(map(str, conf))]
    for t in range(n):
        for seat in (0, 1):
            act = env.steps[t + 1][seat].action or {}
            units = [act.get("farmer") or ["PASS"]] + list(act.get("hands") or [])
            orders = list(act.get("market") or [])
            parts = [str(len(units)), str(len(orders))]
            for u in units: parts += map(str, X.enc_unit(u))
            for o in orders: parts += map(str, X.enc_order(o))
            lines.append(" ".join(parts))
    lines.append("TRUTH")
    for st in env.steps:
        f = st[0].observation.farms
        lines.append(" ".join(["%.0f" % f[0]["money"], "%.0f" % f[1]["money"]] +
                              [str(int(v)) for v in st[0].observation.market["inventory"].values()]))
    lines.append("ROUTES %d %d" % tuple(routes))
    open(path, "w").write("\n".join(lines) + "\n")


def truth_game(job):
    a, b, seed = job
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([load(opp_path(a), "A%s%d" % (a, seed)).agent,
                 load(opp_path(b), "B%s%d" % (b, seed)).agent])
        f = env.steps[-1][0].observation.farms
    return a, b, seed, f[0]["money"] - f[1]["money"]


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "tapes":
        tapes()
    elif mode == "traces":
        os.makedirs(os.path.join(ROOT, "rl", "traces" + SUFFIX), exist_ok=True)
        n = int(sys.argv[2]); off = int(sys.argv[3]) if len(sys.argv) > 3 else 0
        with ProcessPoolExecutor(12) as ex:
            for r in ex.map(trace, TRAIN_SEEDS[off:off + n]):
                print(*r, flush=True)
    elif mode == "xtraces":
        n = int(sys.argv[2]); opps = sys.argv[3].split(",")
        os.makedirs(os.path.join(ROOT, "rl", "xtraces" + SUFFIX), exist_ok=True)
        jobs = [(o, s, seat) for o in opps for s in TRAIN_SEEDS[:n] for seat in (0, 1)]
        with ProcessPoolExecutor(12) as ex:
            for r in ex.map(xtrace, jobs):
                print(*r, flush=True)
    elif mode == "truth":
        out_name = sys.argv[4] if len(sys.argv) > 4 else "truth.json"
        n = int(sys.argv[2]); pairs = [p.split(":") for p in sys.argv[3].split(",")]
        jobs = [(a, b, s) for a, b in pairs for s in TRAIN_SEEDS[:n]]
        out = {}
        with ProcessPoolExecutor(12) as ex:
            for a, b, seed, margin in ex.map(truth_game, jobs):
                out.setdefault("%s:%s" % (a, b), {})[str(seed)] = margin
        json.dump(out, open(os.path.join(ROOT, "rl", out_name), "w"), indent=1)
        for k, v in out.items():
            print(k, "mean %+.0f" % (sum(v.values()) / len(v)), "won %d/%d" % (sum(x > 0 for x in v.values()), len(v)))
