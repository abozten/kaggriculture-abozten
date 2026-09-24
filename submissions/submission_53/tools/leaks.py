"""Leak audit: where does a seat lose units or money inside its own farm?

    python tools/leaks.py OUT.jsonl CAND OPP1,OPP2 N_SEEDS [workers] [seed_base]

Runs the exact interpreter (as gauntlet_fast) with engine hooks and records, for both seats:
  decay        units lost to post-lifespan decay, by crop (and plants that decayed into weeds)
  dried        plants that turned to weed from 2 unwatered days (crop, yield_units lost)
  escaped      animals lost to 2 unfed days
  cap          animal product lost because the tile already held max_held
  care_miss    fed production cycles without the care bonus (units lost = cycles without care)
  overflow     units discarded by the end-of-day shed drop
  floor        units sold at $1, by item
  sold         units / cash sold by item; bought units / cash by item
  harvest      one-time crop harvests: {crop: {yield: count}}
  terminal     units left at the end (shed + inventories + harvestable tile yield), seeds left
  noop         unit-turns by op that changed nothing (incl. PASS), and total unit-turns
"""
import collections, copy, json, os, pickle, sys, time, traceback, contextlib, io
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gauntlet_fast as G  # noqa: E402

REC = None
IDLE = {}  # (seat, day) -> tiles an idle (PASS/no-op) unit stood on that day


def _new():
    d = lambda: collections.defaultdict(int)
    return dict(decay=d(), decay_weed=d(), dried=d(), dried_units=d(), escaped=d(), cap=d(), care_miss=d(),
                care_hit=d(), overflow=d(), floor=d(), sold_u=d(), sold_c=d(), bought_u=d(), bought_c=d(),
                harvest=collections.defaultdict(lambda: collections.defaultdict(int)), noop=d(), turns=d(),
                hire_cost=0, overflow_day=d(), floor_day=d(), idle_opp=d(), idle_kind=d())


def _pid(farms, farm):
    return next((k for k, f in enumerate(farms) if f is farm), -1)


def _patch():
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, "_leaks_patched", False):
        return K
    cur = {"farms": None}
    commit, market, apply_unit = K._commit_unit, K._process_market, K._apply_unit_action
    decay, refresh_p, refresh_a, drop = K._decay_plants, K._daily_refresh_plants, K._daily_refresh_animals, K._drop_inventories_to_shed
    do_hire = K._do_hire

    def process_market(state, env):
        cur["farms"] = state[0].observation.farms
        cur["day"] = int(state[0].observation.get("step", 0) or 0) // 24
        return market(state, env)

    def commit_unit(op, item, price, farm, private, mk, shed_capacity=100):
        ok = commit(op, item, price, farm, private, mk, shed_capacity)
        k = _pid(cur["farms"] or [], farm)
        if ok and k >= 0:
            r = REC[k]
            if op == "SELL":
                r["sold_u"][item] += 1; r["sold_c"][item] += price
                if price <= 1:
                    r["floor"][item] += 1; r["floor_day"][cur["day"]] += 1
            else:
                r["bought_u"][item] += 1; r["bought_c"][item] += price
        return ok

    def hire(farm, private, board_size, mult=1):
        m = farm["money"]
        do_hire(farm, private, board_size, mult)
        k = _pid(cur["farms"] or [], farm)
        if k >= 0:
            REC[k]["hire_cost"] += m - farm["money"]

    def sig(farm, private, idx):
        pos = farm["farmer"] if idx == 0 else (farm["hands"][idx - 1] if idx - 1 < len(farm["hands"]) else None)
        if pos is None:
            return None
        t = farm["tiles"][pos[1]][pos[0]]
        inv = private["inventories"][idx] if idx < len(private["inventories"]) else {}
        return (tuple(pos), json.dumps(t, sort_keys=True, default=str), tuple(sorted(inv.items())),
                tuple(sorted(private["seeds"].items())), tuple(sorted(private["shed"].items())), len(farm["hands"]))

    def apply(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity=100):
        k = _pid(cur["farms"] or [], farm)
        op = (action or ["PASS"])[0] if isinstance(action, (list, tuple)) and action else "PASS"
        before = sig(farm, private, idx) if k >= 0 else None
        tile = None
        if k >= 0 and op == "HARVEST":
            pos = farm["farmer"] if idx == 0 else farm["hands"][idx - 1]
            tile = copy.deepcopy(farm["tiles"][pos[1]][pos[0]])
        res = apply_unit(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity)
        if k >= 0:
            r = REC[k]
            r["turns"][op] += 1
            if before is not None and sig(farm, private, idx) == before:
                r["noop"][op] += 1
                pos = before[0]
                t = farm["tiles"][pos[1]][pos[0]]
                if isinstance(t, dict):
                    kind = "plant" if t.get("kind") == "PLANT" else ("animal" if "animal" in t else t.get("kind"))
                    r["idle_kind"][kind] += 1
                    IDLE.setdefault((k, day), set()).add(pos)
            if tile and isinstance(tile, dict) and tile.get("kind") == "PLANT" and not K.CROPS[tile["crop"]]["ongoing"]:
                pos = farm["farmer"] if idx == 0 else farm["hands"][idx - 1]
                if farm["tiles"][pos[1]][pos[0]] is None:
                    r["harvest"][tile["crop"]][tile["yield_units"]] += 1
        return res

    def decay_plants(farm, step):
        k = _pid(cur["farms"] or [], farm)
        before = {}
        for y, row in enumerate(farm["tiles"]):
            for x, t in enumerate(row):
                if isinstance(t, dict) and t.get("kind") == "PLANT":
                    before[(x, y)] = (t["crop"], t["yield_units"])
        decay(farm, step)
        if k >= 0:
            for (x, y), (crop, u) in before.items():
                t = farm["tiles"][y][x]
                if isinstance(t, dict) and t.get("kind") == "WEED":
                    REC[k]["decay"][crop] += u; REC[k]["decay_weed"][crop] += 1
                elif isinstance(t, dict) and t.get("kind") == "PLANT" and t["yield_units"] < u:
                    REC[k]["decay"][crop] += u - t["yield_units"]
        return None

    def refresh_plants(farm, current_day, turns_per_day):
        k = _pid(cur["farms"] or [], farm)
        if k >= 0:
            for (x, y) in IDLE.get((k, current_day), ()):
                t = farm["tiles"][y][x]
                if isinstance(t, dict) and t.get("kind") == "PLANT" and not t["watered_today"]:
                    cd = K.CROPS[t["crop"]]; age = current_day - t["planted_day"]
                    if not cd["ongoing"] and (cd["max_yield_day"] + 1) // 2 <= age <= cd["max_yield_day"] and t["yield_units"] < cd["max_yield"]:
                        REC[k]["idle_opp"]["water_bonus:" + t["crop"]] += 1
                    elif t["consecutive_unwatered"] >= 1:
                        REC[k]["idle_opp"]["water_save:" + t["crop"]] += 1
                    else:
                        REC[k]["idle_opp"]["water_other:" + t["crop"]] += 1
        before = {}
        for y, row in enumerate(farm["tiles"]):
            for x, t in enumerate(row):
                if isinstance(t, dict) and t.get("kind") == "PLANT":
                    before[(x, y)] = (t["crop"], t["yield_units"])
        refresh_p(farm, current_day, turns_per_day)
        if k >= 0:
            for (x, y), (crop, u) in before.items():
                t = farm["tiles"][y][x]
                if isinstance(t, dict) and t.get("kind") == "WEED":
                    REC[k]["dried"][crop] += 1; REC[k]["dried_units"][crop] += u

    def refresh_animals(farm, day):
        k = _pid(cur["farms"] or [], farm)
        pre = {}
        for y, row in enumerate(farm["tiles"]):
            for x, t in enumerate(row):
                if isinstance(t, dict) and "animal" in t:
                    pre[(x, y)] = copy.deepcopy(t)
        refresh_a(farm, day)
        if k < 0:
            return
        for (x, y), t in pre.items():
            a = K.ANIMALS[t["animal"]]
            now = farm["tiles"][y][x]
            if "animal" not in now:
                REC[k]["escaped"][t["animal"]] += 1
                continue
            dsf = day + 1 - t["placed_day"] - a["first_yield_day"]
            if dsf >= 0 and dsf % a["interval"] == 0 and t["fed_today"]:
                want = 1 + t.get("pending_care_bonus", 0)
                REC[k]["cap"][a["product"]] += t["yield_units"] + want - now["yield_units"]
            if t["fed_today"]:
                REC[k]["care_hit" if t["cared_today"] else "care_miss"][t["animal"]] += 1
            if (x, y) in IDLE.get((k, day), ()):
                if t["fed_today"] and not t["cared_today"]:
                    REC[k]["idle_opp"]["care:" + t["animal"]] += 1
                if t.get("fertilizer_available"):
                    REC[k]["idle_opp"]["fert:" + t["animal"]] += 1

    def drop_inv(private, capacity):
        k = next((i for i, s in enumerate(cur.get("states") or []) if s.observation.private is private), -1)
        before = collections.Counter()
        for inv in private["inventories"]:
            for it, n in inv.items():
                before[it] += max(0, n)
        shed0 = collections.Counter(private["shed"])
        drop(private, capacity)
        if k >= 0:
            got = collections.Counter(private["shed"]); got.subtract(shed0)
            for it, n in before.items():
                if n - got.get(it, 0) > 0:
                    REC[k]["overflow"][it] += n - got.get(it, 0); REC[k]["overflow_day"][cur.get("day", -1)] += n - got.get(it, 0)

    interp = K.interpreter

    def interpreter(state, env):
        cur["states"] = state
        cur["farms"] = state[0].observation.farms if hasattr(state[0].observation, "farms") else None
        return interp(state, env)

    K._commit_unit, K._process_market, K._apply_unit_action = commit_unit, process_market, apply
    K._decay_plants, K._daily_refresh_plants, K._daily_refresh_animals = decay_plants, refresh_plants, refresh_animals
    K._drop_inventories_to_shed, K._do_hire, K.interpreter = drop_inv, hire, interpreter
    K._leaks_patched = True
    return K


def rollout(agents, seed):
    import fastsim
    K = _patch()
    state, env = fastsim.new_state(seed, 720)
    for step in range(1, 720):
        for i, s in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
            s.action = agents[i](obs)
        K.interpreter(state, env)
        state[0].observation.step = step
        if all(s.status != "ACTIVE" for s in state):
            break
    o = state[0].observation
    term = []
    for k in (0, 1):
        pv = state[k].observation.private
        left = collections.Counter(pv["shed"])
        for inv in pv["inventories"]:
            left.update({a: b for a, b in inv.items() if b > 0})
        for row in o.farms[k]["tiles"]:
            for t in row:
                if isinstance(t, dict) and t.get("yield_units", 0) > 0:
                    left["tile:" + (t.get("crop") or t.get("animal") or "?")] += t["yield_units"]
        term.append(dict(left=dict(left), seeds={a: b for a, b in pv["seeds"].items() if b}))
    return [o.farms[0]["money"], o.farms[1]["money"]], term


def _plain(x):
    if isinstance(x, dict):
        return {str(a): _plain(b) for a, b in x.items()}
    return x


def play(job):
    global REC
    a, b, seed = job
    t0 = time.time()
    try:
        REC = [_new(), _new()]; IDLE.clear()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            m, term = rollout([G._agent(a), G._agent(b)], seed)
        return dict(a=a, b=b, seed=seed, m=m, rec=[_plain(REC[0]), _plain(REC[1])], term=term, secs=round(time.time() - t0, 1))
    except Exception:
        return dict(a=a, b=b, seed=seed, error=traceback.format_exc()[-1200:])


def main():
    out, cand, opps, n = sys.argv[1], sys.argv[2], sys.argv[3].split(","), int(sys.argv[4])
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 11
    base = int(sys.argv[6]) if len(sys.argv) > 6 else 424243
    seeds = [base + 104729 * i for i in range(n)]
    jobs = [(cand, o, s) for o in opps for s in seeds] + [(o, cand, s) for o in opps for s in seeds]
    with ProcessPoolExecutor(max_workers=workers) as ex, open(out, "a", buffering=1) as fo:
        for fu in as_completed([ex.submit(play, j) for j in jobs]):
            r = fu.result()
            fo.write(json.dumps(r) + "\n")
            print(r["a"], r["b"], r["seed"], r.get("m", r.get("error", "")[-300:]), r.get("secs"), flush=True)


if __name__ == "__main__":
    main()
