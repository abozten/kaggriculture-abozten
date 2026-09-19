"""Every path that destroys stock: mid-day DROP overflow, the day-end drop, and
whatever is still in a worker's hands when the episode ends."""
import contextlib, importlib.util, io, os, collections, statistics, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
SUBS = os.path.join(ROOT, "submissions")
SEEDS = [700, 900, 1000, 1030, 1777, 2222, 2500, 3333, 4100, 5200, 5400, 6000,
         6100, 7007, 8080, 9111, 12345, 20250, 31337, 42424]
CAND = os.environ.get("KG_A", "16")

def load(p, a):
    s = importlib.util.spec_from_file_location(a, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m.agent

def run(seed):
    import kaggle_environments.envs.kaggriculture.kaggriculture as K
    box = {"prices": {}, "pid": 0}
    lost = {"DROP": collections.Counter(), "DAYEND": collections.Counter()}
    val = {"DROP": 0.0, "DAYEND": 0.0}
    order = {}

    o_unit = K._apply_unit_action
    def unit(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity=100):
        pid = order.setdefault(id(private), len(order) % 2)
        if pid == 0 and isinstance(action, list) and action and action[0] == "DROP":
            inv = private["inventories"][idx] if idx < len(private["inventories"]) else {}
            before_inv = dict(inv); before_shed = sum(private["shed"].values())
            o_unit(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity)
            moved = sum(private["shed"].values()) - before_shed
            gone = sum(max(0, int(v)) for v in before_inv.values()) - moved
            if gone > 0:
                lost["DROP"]["UNITS"] += gone
                val["DROP"] += gone * statistics.mean(
                    [box["prices"].get(k, 0) for k in before_inv] or [0])
            return
        return o_unit(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity)

    o_drop = K._drop_inventories_to_shed
    def drop(private, capacity):
        pid = order.setdefault(id(private), len(order) % 2)
        before_shed = sum(private["shed"].values())
        inc = collections.Counter()
        for inv in private["inventories"]:
            for it, n in inv.items():
                if n > 0: inc[it] += n
        o_drop(private, capacity)
        if pid == 0:
            gone = sum(inc.values()) - (sum(private["shed"].values()) - before_shed)
            if gone > 0:
                lost["DAYEND"]["UNITS"] += gone
                val["DAYEND"] += gone * statistics.mean(
                    [box["prices"].get(k, 0) for k in inc] or [0])
    K._apply_unit_action = unit; K._drop_inventories_to_shed = drop
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make
            inner = load(os.path.join(SUBS, "submission_%s" % CAND, "main.py"), "A")
            def a(obs, cfg=None):
                box["prices"] = (obs.get("market") or {}).get("prices") or box["prices"]
                return inner(obs, cfg)
            env = make("kaggriculture", configuration={"episodeSteps": 721, "seed": seed}, debug=False)
            env.run([a, load(os.path.join(SUBS, "submission_18", "main.py"), "B")])
            last = env.steps[-1]
            farms = last[0].observation.farms
            prices = last[0].observation.market["prices"]
            priv = last[0].observation.private
    finally:
        K._apply_unit_action = o_unit; K._drop_inventories_to_shed = o_drop
    held = collections.Counter()
    for inv in (priv.get("inventories") or []):
        for it, n in (inv or {}).items():
            if n > 0: held[it] += n
    shed_left = {k: v for k, v in (priv.get("shed") or {}).items() if v > 0}
    buzzer_val = sum(prices.get(k, 0) * v for k, v in held.items()) + \
                 sum(prices.get(k, 0) * v for k, v in shed_left.items())
    return (seed, farms[0]["money"], lost["DROP"]["UNITS"], val["DROP"],
            lost["DAYEND"]["UNITS"], val["DAYEND"], sum(held.values()),
            sum(shed_left.values()), buzzer_val, dict(held))

if __name__ == "__main__":
    rows = sorted(ProcessPoolExecutor and [])
    out = []
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1) as pool:
        for r in pool.map(run, SEEDS): out.append(r)
    out.sort()
    print("candidate sub%s -- every path that destroys stock\n" % CAND)
    print("%-7s %9s | %7s %8s | %7s %8s | %7s %7s %9s" %
          ("seed", "money", "dropU", "drop$", "dayU", "day$", "heldU", "shedU", "buzzer$"))
    tot = collections.defaultdict(list)
    for s, m, du, dv, yu, yv, hu, su, bv, held in out:
        print("%-7d %9d | %7d %8.0f | %7d %8.0f | %7d %7d %9.0f %s"
              % (s, m, du, dv, yu, yv, hu, su, bv, dict(list(held.items())[:4]) if hu else ""))
        tot["drop"].append(dv); tot["day"].append(yv); tot["buzz"].append(bv)
    for k, label in (("drop", "mid-day DROP overflow"), ("day", "day-end drop overflow"),
                     ("buzz", "still held at the buzzer")):
        v = tot[k]
        print("%-26s mean $%7.0f  median $%6.0f  worst $%7.0f  games affected %2d/%d"
              % (label, statistics.mean(v), statistics.median(v), max(v),
                 sum(1 for x in v if x > 0), len(v)))
