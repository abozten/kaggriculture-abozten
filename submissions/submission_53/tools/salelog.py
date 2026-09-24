"""Instrumented local games: exact per-unit sale log + per-step market book (sub 53 step 0).

    python tools/salelog.py OUT.jsonl A:B:SEED[,A:B:SEED...] [workers]
    python tools/salelog.py --oracle OUT.jsonl [H ...]     # hold-oracle bound per item

Each game row: shops (per step), inv[item] (book after the market+town tick of each step),
sales: [step, pid, item, price, inv_before] per committed unit.

The oracle asks, per seat, for every lot it actually sold: had that lot been held and sold
at the best turn within H (same book, minus our own later sales), what would it have fetched?
It keeps the rival's actual sales fixed, so it is an upper bound for a sell/hold controller.
"""
import contextlib, io, json, math, os, sys, collections
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CASH = ("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL")


def play(spec):
    a, b, seed = spec.split(":")
    import gauntlet
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    sales = []
    orig_commit = K._commit_unit
    orig_town = K._town_consume
    cur = {"step": -1, "pid": None}

    def commit(op, item, price, farm, private, market, shed_capacity=100):
        inv0 = market["inventory"].get(item)
        ok = orig_commit(op, item, price, farm, private, market, shed_capacity)
        if ok and op == "SELL" and item in CASH:
            pid = cur["farms"].index(farm) if farm in cur["farms"] else -1
            sales.append([cur["step"], pid, item, price, inv0])
        return ok

    book = []
    shops = []

    def town(env, state, step):
        orig_town(env, state, step)
        m = state[0].observation.market
        book.append({i: m["inventory"][i] for i in CASH})
        shops.append(list(state[0].observation.town["unlocked_shops"]))

    orig_market = K._process_market

    def market(state, env):
        cur["step"] = state[0].observation.step
        cur["farms"] = state[0].observation.farms
        return orig_market(state, env)

    K._commit_unit, K._town_consume, K._process_market = commit, town, market
    try:
        gauntlet._CACHE.clear()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            env = make("kaggriculture", configuration={"seed": int(seed), "episodeSteps": 720}, debug=False)
            env.run([gauntlet._agent(a), gauntlet._agent(b)])
    finally:
        K._commit_unit, K._town_consume, K._process_market = orig_commit, orig_town, orig_market
    f = env.steps[-1][0].observation.farms
    return dict(a=a, b=b, seed=int(seed), m=[f[0]["money"], f[1]["money"]], sales=sales,
                inv={i: [x[i] for x in book] for i in CASH}, shops=shops)


def _price(item, inv):
    from kaggle_environments.envs.kaggriculture.kaggriculture import market_price
    return market_price(item, inv)


def oracle(path, hs):
    rows = [json.loads(l) for l in open(path)]
    tot = collections.defaultdict(lambda: collections.defaultdict(float))
    for r in rows:
        for pid in (0, 1):
            name = (r["a"], r["b"])[pid]
            opp = (r["b"], r["a"])[pid]
            mine = [s for s in r["sales"] if s[1] == pid]
            # our own cumulative sales (inventory-adding) per item by step
            own_by = collections.defaultdict(lambda: collections.Counter())
            for s in mine:
                if s[3] > 1:
                    own_by[s[2]][s[0]] += 1
            lots = collections.defaultdict(list)
            for s in mine:
                lots[(s[0], s[2])].append(s)
            for (t, item), units in lots.items():
                n = len(units)
                got = sum(u[3] for u in units)
                inv = r["inv"][item]
                cum = own_by[item]
                for H in hs:
                    best = got
                    own_after = 0
                    for tau in range(t + 1, min(t + H, 717) + 1):
                        own_after += cum.get(tau - 1, 0) if tau - 1 > t else 0
                        # book before our lot at tau, excluding our own sales in (t, tau)
                        # and this lot itself (it was sold at t, and is still in the book)
                        base = inv[tau - 1] - n - own_after
                        v = sum(_price(item, base + k) for k in range(n))
                        best = max(best, v)
                    tot[(name, opp, H)][item] += best - got
                tot[(name, opp, 0)][item] += got
    games = collections.Counter((r["a"], r["b"]) for r in rows)
    ng = collections.Counter()
    for (a, b), n in games.items():
        ng[(a, b)] += n; ng[(b, a)] += n
    for key in sorted(tot):
        name, opp, H = key
        n = ng[(name, opp)]
        d = tot[key]
        lab = "revenue" if H == 0 else f"oracle+ H={H}"
        print(f"{name:8s} vs {opp:8s} {lab:14s} " + " ".join(f"{i[:5]}={d[i]/n:+8.0f}" for i in CASH) + f"  ALL={sum(d.values())/n:+9.0f}")


if __name__ == "__main__":
    if sys.argv[1] == "--oracle":
        oracle(sys.argv[2], [int(x) for x in sys.argv[3:]] or [12, 24, 48])
        sys.exit()
    out, specs = sys.argv[1], sys.argv[2].split(",")
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    with ProcessPoolExecutor(w) as ex, open(out, "a", buffering=1) as fo:
        for r in ex.map(play, specs):
            fo.write(json.dumps(r) + "\n")
            print(r["a"], r["b"], r["seed"], r["m"], len(r["sales"]), flush=True)
