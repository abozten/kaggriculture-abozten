"""Per-seat economic anatomy from ladder replays or local games (sub 51 step 0).

    python tools/anatomy.py OUT.jsonl --replays "replays/dsm/*.json" [--teams DSM,abozten]
    python tools/anatomy.py OUT.jsonl --local sub50:herd_safe:5550001,...   (both seats are recorded)
    python tools/anatomy.py --report OUT.jsonl [OUT2.jsonl ...] [--groups DSM,abozten,sub50]

Sales are exact: a SELL is clipped by what the seat held at the previous observation plus what it
gathered or bought that turn (a plain shed-only clip misses same-turn drop+sell and undercounted our
strawberries 3x). Animal production is reconstructed per end-of-day from the engine rules: a tick pays
1 + banked care bonus, capped at max_held; the difference is logged as cap waste.
"""
import argparse, collections, contextlib, glob, io, json, os, statistics, sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ANIMALS = {"GOOSE": (4, 1, 4, "EGG"), "COW": (8, 2, 6, "MILK"), "SHEEP": (6, 3, 6, "WOOL")}  # first, interval, max_held, product
PRODUCT_OF = {k: v[3] for k, v in ANIMALS.items()}
ITEMS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
SEED_COST = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}
ANIMAL_COST = {"GOOSE": 300, "COW": 400, "SHEEP": 500}
LAND = (1000, 2000, 4000)


def _hold(o, item):
    p = o.get("private") or {}
    return p.get("shed", {}).get(item, 0) + sum(x.get(item, 0) for x in p.get("inventories", []) if isinstance(x, dict))


def _item(tile):
    if not isinstance(tile, dict):
        return None
    return tile.get("crop") if tile.get("kind") == "PLANT" else PRODUCT_OF.get(tile.get("animal"))


def _v():
    return [0] * 30


def seat(st, i):
    """Anatomy of seat i over a list of kaggle steps (dicts)."""
    n = len(st)
    sold = collections.defaultdict(_v); rev = collections.defaultdict(_v); gathered = collections.defaultdict(_v)
    produced = collections.defaultdict(_v); planted = collections.defaultdict(_v)
    spend = collections.Counter(); bought = collections.Counter()
    hires = _v(); money = _v(); quad = {}
    an = {k: collections.Counter() for k in ANIMALS}
    an_days = {k: _v() for k in ANIMALS}
    placed = collections.defaultdict(list)
    cash_min_d2_5 = None
    for t in range(1, n):
        pv, o = st[t - 1][i]["observation"], st[t][i]["observation"]
        a = st[t][i].get("action") or {}
        pf, f = pv["farms"][i], o["farms"][i]
        d = min((t - 1) // 24, 29)
        eod = t % 24 == 0
        hires[d] = max(hires[d], f.get("hires_today", 0) if not eod else pf.get("hires_today", 0))
        for q in f["unlocked_quadrants"]:
            quad.setdefault(q, d)
        if 2 <= d <= 5:
            cash_min_d2_5 = f["money"] if cash_min_d2_5 is None else min(cash_min_d2_5, f["money"])
        if eod:
            money[d] = f["money"]
        # tiles: gathering (decrease), crop growth (increase, non-eod), planting, animals at eod
        gain = collections.Counter()
        for y, row in enumerate(pf["tiles"]):
            for x, p in enumerate(row):
                c = f["tiles"][y][x]
                it_p, it_c = _item(p), _item(c)
                py = p.get("yield_units", 0) if it_p else 0
                cy = c.get("yield_units", 0) if it_c == it_p and it_p else 0
                if it_p and cy < py and not (eod and it_p in PRODUCT_OF.values()):
                    gain[it_p] += py - cy
                if isinstance(c, dict) and c.get("kind") == "PLANT" and not (isinstance(p, dict) and p.get("kind") == "PLANT" and p.get("crop") == c.get("crop")):
                    planted[c["crop"]][d] += 1
                if it_c and it_c == it_p and cy > py and isinstance(c, dict) and c.get("kind") == "PLANT":
                    produced[it_c][d] += cy - py
                if isinstance(c, dict) and c.get("animal") and not (isinstance(p, dict) and p.get("animal")):
                    placed[c["animal"]].append(d)
                if eod and isinstance(p, dict) and p.get("animal"):
                    sp = p["animal"]; first, iv, cap, prod = ANIMALS[sp]; A = an[sp]
                    A["animal_days"] += 1; an_days[sp][d] += 1
                    if not (isinstance(c, dict) and c.get("animal") == sp):
                        A["escaped"] += 1
                        continue
                    fed = c.get("consecutive_unfed", 1) == 0
                    A["fed_days"] += fed
                    tick = (d + 1 - c.get("placed_day", 0) - first) >= 0 and (d + 1 - c.get("placed_day", 0) - first) % iv == 0
                    pend = p.get("pending_care_bonus", 0) or 0
                    newp = c.get("pending_care_bonus", 0) or 0
                    A["care_days"] += (newp == 1) if tick else (newp == pend + 1)
                    if tick:
                        A["ticks"] += 1
                        exp = 1 + (pend if fed else 0)
                        got = max(0, c.get("yield_units", 0) - py)
                        A["base"] += 1; A["bonus"] += exp - 1; A["produced"] += got; A["cap_waste"] += max(0, exp - got)
                        produced[prod][d] += got
                    A["held_eod_sum"] += c.get("yield_units", 0)
        for it, g in gain.items():
            gathered[it][d] += g
        avail = {it: _hold(pv, it) + gain[it] for it in ITEMS}
        req = collections.Counter(); got = collections.Counter()
        orders = [m for m in (a.get("market") or []) if m][:10]  # maxMarketOrdersPerTurn: extras are dropped
        for m in orders:
            op = m[0]
            if op == "SELL" and len(m) > 2 and m[1] in avail:
                k = max(0, min(int(m[2]), avail[m[1]])); avail[m[1]] -= k; req[m[1]] += k
            elif op == "BUY_PRODUCT" and len(m) > 2:
                k = int(m[2]); price = pv["market"]["prices"].get(m[1], 0)
                bought[m[1]] += k; spend["product_" + m[1]] += k * price; avail[m[1]] = avail.get(m[1], 0) + k; got[m[1]] += k
        for it, k in req.items():
            # never count more than actually left holdings (orders can fail silently and repeat next turn)
            out = _hold(pv, it) + gain[it] + got[it] - _hold(o, it)
            k = max(0, min(k, out))
            sold[it][d] += k; rev[it][d] += k * pv["market"]["prices"].get(it, 0)
        for m in orders:
            op = m[0]
            if op == "BUY_PRODUCT":
                continue
            elif op == "BUY_SEED" and len(m) > 2:
                spend["seed_" + m[1]] += int(m[2]) * SEED_COST.get(m[1], 0)
            elif op == "BUY_ANIMAL" and len(m) > 2:
                spend["animal_" + m[1]] += int(m[2]) * ANIMAL_COST.get(m[1], 0)
    # BUY_* spend above is requested, not confirmed; confirm animals/land by state
    fin = [st[-1][k]["observation"]["farms"][k]["money"] for k in (0, 1)]
    for sp in ANIMALS:
        an[sp]["max_count"] = max(an_days[sp]) if an_days[sp] else 0
    return dict(
        money=fin[i], opp_money=fin[1 - i], money_by_day=money, cash_min_d2_5=cash_min_d2_5,
        hires_by_day=hires, quad_day=quad, planted={k: v for k, v in planted.items()},
        sold={k: v for k, v in sold.items()}, rev={k: v for k, v in rev.items()},
        gathered={k: v for k, v in gathered.items()}, produced={k: v for k, v in produced.items()},
        animals={k: dict(v) for k, v in an.items()}, animal_count_by_day=an_days,
        placed={k: v for k, v in placed.items()}, spend=dict(spend), bought=dict(bought))


def market_cash(st):
    """Re-price every market order of both seats with the engine's per-unit lockstep.

    Sell caps come from observed holdings outflow; BUY caps from simulated money and the shed cap.
    Money only moves in the market phase, so each turn is checked against the real money delta:
    returns ({pid: {"OP:ITEM": [units by day, cash by day]}}, match stats)."""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    out = [collections.defaultdict(lambda: [[0] * 30, [0] * 30]) for _ in (0, 1)]
    stats = collections.Counter()
    for t in range(1, len(st)):
        pvs = [st[t - 1][p]["observation"] for p in (0, 1)]; os_ = [st[t][p]["observation"] for p in (0, 1)]
        inv = dict(pvs[0]["market"]["inventory"]); d = min((t - 1) // 24, 29)
        queues, sell_cap, money, hires, shed_room = [], [], [], [], []
        for p in (0, 1):
            a = st[t][p].get("action") or {}
            q = [m for m in (a.get("market") or []) if isinstance(m, list) and m][:10]
            queues.append(q)
            pv, o = pvs[p], os_[p]
            gain = collections.Counter()
            for y, row in enumerate(pv["farms"][p]["tiles"]):
                for x, tp in enumerate(row):
                    it = _item(tp)
                    if it:
                        c = o["farms"][p]["tiles"][y][x]
                        cy = c.get("yield_units", 0) if _item(c) == it else 0
                        if cy < tp.get("yield_units", 0) and not (t % 24 == 0 and it in PRODUCT_OF.values()):
                            gain[it] += tp["yield_units"] - cy
            bought = collections.Counter(m[1] for m in q if m[0] == "BUY_PRODUCT" for _ in range(1))
            cap = {}
            for it in ITEMS:
                shed_o = ((o.get("private") or {}).get("shed", {})).get(it, 0)
                req = sum(int(m[2]) for m in q if m[0] == "SELL" and len(m) > 2 and m[1] == it)
                if req and shed_o > 0 and t % 24:
                    cap[it] = req  # something left in the shed after the market: every sell filled
                else:
                    cap[it] = max(0, _hold(pv, it) + gain[it] - _hold(o, it) + sum(int(m[2]) for m in q if m[0] == "BUY_PRODUCT" and m[1] == it))
            sell_cap.append(cap)
            money.append(pv["farms"][p]["money"]); hires.append(pv["farms"][p].get("hires_today", 0))
            shed_room.append(10 ** 9)
        start = list(money)
        for i in range(max(len(q) for q in queues) if queues else 0):
            ost = [None, None]
            for p in (0, 1):
                if i < len(queues[p]):
                    m = queues[p][i]; op = m[0]
                    if op == "HIRE":
                        c = K._fib(hires[p])
                        if money[p] >= c:
                            money[p] -= c; hires[p] += 1
                    elif op == "BUY_LAND":
                        k = len(pvs[p]["farms"][p]["unlocked_quadrants"]) - 1
                        if k < 3 and money[p] >= LAND[k] and len(os_[p]["farms"][p]["unlocked_quadrants"]) > k + 1:
                            money[p] -= LAND[k]
                    elif op in ("SELL", "BUY_PRODUCT", "BUY_SEED", "BUY_ANIMAL") and len(m) > 2:
                        try:
                            n = int(m[2])
                        except Exception:
                            n = 0
                        if n > 0:
                            ost[p] = [op, m[1], n]
            while True:
                quoted = [None, None]
                for p in (0, 1):
                    s = ost[p]
                    if not s or s[2] <= 0:
                        continue
                    op, it = s[0], s[1]
                    if op == "SELL" and it in ITEMS:
                        quoted[p] = K.market_price(it, inv[it])
                    elif op == "BUY_PRODUCT" and it in ("WHEAT", "FERTILIZER"):
                        quoted[p] = K.market_price(it, inv[it] - 1)
                    elif op == "BUY_SEED" and it in SEED_COST:
                        quoted[p] = SEED_COST[it]
                    elif op == "BUY_ANIMAL" and it in ANIMAL_COST:
                        quoted[p] = ANIMAL_COST[it]
                    else:
                        ost[p] = None
                if all(x is None for x in quoted):
                    break
                any_ok = False
                for p in (0, 1):
                    price = quoted[p]
                    if price is None:
                        continue
                    op, it = ost[p][0], ost[p][1]
                    if op == "SELL":
                        ok = sell_cap[p].get(it, 0) > 0
                        if ok:
                            sell_cap[p][it] -= 1; money[p] += price
                            if price > 1:
                                inv[it] += 1
                    else:
                        ok = money[p] >= price
                        if ok:
                            money[p] -= price
                            if op == "BUY_PRODUCT":
                                inv[it] -= 1
                    if ok:
                        ost[p][2] -= 1; any_ok = True
                        row = out[p][f"{op}:{it}"]; row[0][d] += 1; row[1][d] += price if op == "SELL" else -price
                    else:
                        ost[p] = None
                if not any_ok:
                    break
        for p in (0, 1):
            real = os_[p]["farms"][p]["money"] - start[p]; sim = money[p] - start[p]
            stats["turns"] += 1; stats["exact"] += real == sim; stats["abs_err"] += abs(real - sim)
            if real != sim:
                row = out[p]["RESIDUAL:?"]; row[1][d] += real - sim
    return [dict(v) for v in out], dict(stats)


def from_replay(path, teams):
    try:
        r = json.load(open(path))
    except Exception as e:
        return [dict(error=str(e), path=path)]
    if not isinstance(r, dict) or not isinstance(r.get("info"), dict):
        return []
    names = r["info"]["TeamNames"]
    keep = [i for i, t in enumerate(names) if not teams or t in teams]
    if not keep:
        return []
    mc, stats = market_cash(r["steps"])  # engine re-pricing, validated vs the instrumented ledger
    return [dict(label=names[i], opp=names[1 - i], seat=i, ep=r["info"]["EpisodeId"], cash=mc[i], cash_check=stats,
                 **seat(r["steps"], i)) for i in keep]


_LEDGER = {}


def _instrument():
    """Log every committed market unit with its exact price: {(player, op, item): [cash by day]}."""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, "_anatomy_patched", False):
        return
    commit, market = K._commit_unit, K._process_market
    cur = {"step": 0, "pid": None}

    def process(state, env):
        cur["step"] = int(state[0].observation.get("step", 0) or 0)
        return market(state, env)

    def commit_unit(op, item, price, farm, private, mk, shed_capacity=100):
        ok = commit(op, item, price, farm, private, mk, shed_capacity)
        if ok:
            pid = next((k for k, f in enumerate(cur["farms"]) if f is farm), -1) if cur.get("farms") else -1
            key = (pid, op, item); d = min(cur["step"] // 24, 29)
            row = _LEDGER.setdefault(key, [[0] * 30, [0] * 30])
            row[0][d] += 1; row[1][d] += price if op == "SELL" else -price
        return ok

    def process_with_farms(state, env):
        cur["farms"] = state[0].observation.farms
        return process(state, env)

    K._commit_unit, K._process_market, K._anatomy_patched = commit_unit, process_with_farms, True


def from_local(spec):
    a, b, seed = spec.split(":")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gauntlet51 import gauntlet  # sub 50 runner with sub 51 variants registered
    from kaggle_environments import make
    _instrument(); _LEDGER.clear()
    gauntlet._CACHE.clear()  # agents keep module-level per-seat state: reload per game
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make("kaggriculture", configuration={"seed": int(seed), "episodeSteps": 720}, debug=False)
        env.run([gauntlet._agent(a), gauntlet._agent(b)])
    st = json.loads(json.dumps(env.toJSON()))["steps"]
    out = []
    for k, n in enumerate((a, b)):
        cash = {f"{op}:{item}": v for (pid, op, item), v in _LEDGER.items() if pid == k}
        out.append(dict(label=n, opp=(b, a)[k], seat=k, ep=spec, cash=cash,
                        shops=list(st[-1][0]["observation"]["town"]["unlocked_shops"]), **seat(st, k)))
    return out


def _job(x):
    kind, arg, teams = x
    try:
        return from_replay(arg, teams) if kind == "r" else from_local(arg)
    except Exception:
        import traceback
        return [dict(error=traceback.format_exc()[-600:], path=arg)]


def report(files, groups):
    rows = [json.loads(l) for f in files for l in open(f) if '"error"' not in l]
    labels = groups or sorted({r["label"] for r in rows}, key=lambda s: -sum(r["label"] == s for r in rows))[:8]
    med = lambda xs: statistics.median(xs) if xs else 0
    S = lambda r, k, it: sum(r[k].get(it, [0] * 30))
    for L in labels:
        R = [r for r in rows if r["label"] == L]
        if not R:
            continue
        n = len(R)
        print(f"\n=== {L}  n={n}  W={sum(r['money'] > r['opp_money'] for r in R)}  final med ${med([r['money'] for r in R]):,.0f}")
        print(f"  money end d0-8: {[round(med([r['money_by_day'][d] for r in R])) for d in range(9)]}  cash min d2-5 med {med([r['cash_min_d2_5'] or 0 for r in R]):.0f}")
        print(f"  hires d0-11: {[round(med([r['hires_by_day'][d] for r in R])) for d in range(12)]}  total {med([sum(r['hires_by_day']) for r in R])}")
        print("  land day:", {q: med([r['quad_day'].get(q, 99) for r in R]) for q in ('NE', 'SW', 'SE')})
        print("  product      produced gathered  sold   revenue  $/unit first_sale_day")
        tot = 0
        for it in ITEMS:
            u = sum(S(r, 'sold', it) for r in R) / n; v = sum(S(r, 'rev', it) for r in R) / n; tot += v if it not in ('WHEAT', 'FERTILIZER') else 0
            fs = med([next((d for d in range(30) if r['sold'].get(it, [0] * 30)[d]), 30) for r in R])
            print(f"  {it:11s} {sum(S(r,'produced',it) for r in R)/n:7.0f} {sum(S(r,'gathered',it) for r in R)/n:8.0f} {u:6.0f} {v:9.0f} {v/max(u,1):7.0f} {fs:5}")
        wb = sum(r['spend'].get('product_WHEAT', 0) for r in R) / n
        print(f"  non-wheat/fert revenue ${tot:,.0f};  wheat bought ${wb:,.0f} -> wheat net ${sum(S(r,'rev','WHEAT') for r in R)/n - wb:,.0f}  (quote-priced, approximate)")
        C = [r for r in R if 'cash' in r]
        if C:
            agg = collections.Counter(); units = collections.Counter()
            for r in C:
                for k, (u, v) in r['cash'].items():
                    agg[k] += sum(v); units[k] += sum(u)
            m = len(C)
            print("  EXACT cash ledger (engine-instrumented, per game):")
            for k in sorted(agg, key=lambda k: -abs(agg[k])):
                print(f"    {k:22s} units {units[k]/m:7.0f}  cash {agg[k]/m:+10,.0f}  avg {agg[k]/max(units[k],1):7.1f}")
            wn = (agg['SELL:WHEAT'] + agg['BUY_PRODUCT:WHEAT']) / m
            hires = sum(sum(sum((1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610)[:h]) for h in r['hires_by_day']) for r in C) / m
            land = sum(sum(LAND[k] for k, q in enumerate(('NE', 'SW', 'SE')) if q in r['quad_day']) for r in C) / m
            print(f"    wheat net (sell+buy) {wn:+,.0f};  reconcile: 3000+ledger-hires-land = {3000 + sum(agg.values())/m - hires - land:,.0f} vs final {sum(r['money'] for r in C)/m:,.0f}")
        print("  animal  maxN  animal_days fed%  care%  ticks  base bonus cap_waste  placed(first days)")
        for sp in ANIMALS:
            A = collections.Counter()
            for r in R:
                A.update(r['animals'][sp])
            ad = max(A['animal_days'], 1)
            pl = med([min(r['placed'].get(sp, [99])) for r in R])
            print(f"  {sp:6s} {med([r['animals'][sp].get('max_count', 0) for r in R]):5} {A['animal_days']/n:9.1f} {100*A['fed_days']/ad:5.0f} {100*A['care_days']/ad:5.0f} {A['ticks']/n:6.1f} {A['base']/n:5.1f} {A['bonus']/n:5.1f} {A['cap_waste']/n:7.1f}   first placed d{pl}")
        print("  planted by day (sum, d0-15):")
        for c in ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON'):
            print(f"    {c:10s}", [round(sum(r['planted'].get(c, [0] * 30)[d] for r in R) / n, 1) for d in range(16)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="*")
    ap.add_argument("--replays"); ap.add_argument("--teams", default=""); ap.add_argument("--local", default="")
    ap.add_argument("--report", action="store_true"); ap.add_argument("--groups", default=""); ap.add_argument("--workers", type=int, default=10)
    x = ap.parse_args()
    if x.report:
        return report(x.out, [g for g in x.groups.split(",") if g])
    teams = {t for t in x.teams.split(",") if t}
    jobs = [("r", p, teams) for p in sorted(glob.glob(x.replays or "", recursive=True))] + [("l", s, None) for s in x.local.split(",") if s]
    with ProcessPoolExecutor(x.workers) as ex, open(x.out[0], "a", buffering=1) as fo:
        k = 0
        for rows in ex.map(_job, jobs):
            for r in rows:
                fo.write(json.dumps(r) + "\n")
            k += 1
            if k % 10 == 0:
                print(f"{k}/{len(jobs)}", flush=True)
    print("done", len(jobs))


if __name__ == "__main__":
    main()
