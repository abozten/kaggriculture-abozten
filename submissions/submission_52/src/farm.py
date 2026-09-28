"""Sub 52: closed-loop farm agent built from scratch (no recorded tape).

Every turn the agent re-derives what each tile needs from its observed state (care engine), routes
units to the nearest pending tile (router) and, at hour 0, buys the day's inputs and hires just enough
hands for the day's task load (daily manager). A season plan (dated land, animal and crop commitments
plus a wheat/carrot filler) says what the farm should hold; `PLAN` is the step-1 fidelity plan.
"""
import math
import time
from routing import Stop, Vehicle, solve, route_time, cost as route_cost, near_shed, shortfall

BOARD = 10
SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
MOVES = {"NORTH": (0, -1), "SOUTH": (0, 1), "EAST": (1, 0), "WEST": (-1, 0)}
CROPS = {  # seed, first_yield_day, max_yield_day, interval, max_yield, ongoing
    "WHEAT": (10, 2, 4, 0, 6, False), "CARROT": (20, 2, 3, 0, 4, False),
    "TOMATO": (50, 8, 8, 1, 4, True), "STRAWBERRY": (100, 10, 10, 2, 4, True),
    "MELON": (80, 10, 12, 0, 6, False)}
ANIMALS = {  # cost, structure, first_yield_day, interval, max_held, product
    "GOOSE": (300, "COOP", 4, 1, 4, "EGG"), "COW": (400, "PASTURE", 8, 2, 6, "MILK"),
    "SHEEP": (500, "PASTURE", 6, 3, 6, "WOOL")}
PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
HARVEST_AGE = {"WHEAT": 3, "CARROT": 3, "MELON": 10}      # one-time crops
FERT_AGE = {"WHEAT": 1, "CARROT": 1, "MELON": 6}           # one fertilizer covers ages a..a+2
LAND_PRICE = (1000, 2000, 4000)
LAND_ORDER = ("NE", "SW", "SE")
LAST_DAY = 29
CARGO_DROP = 14            # a unit carrying this much produce walks it to the shed
ZONE_PENALTY = 0
SWEEP_ROUTING = True
FORECAST_DAYS = 3          # cash-flow horizon for purchases
CASH_FLOOR = 20
HIRE_MARGIN = 2            # cash kept after a hire (feed is held back by the forecast)
SALE_HAIRCUT = 0.8         # forecast sales at this share of today's price
EXPECT_YIELD = {"CARROT": 3, "MELON": 5}
WHEAT_YIELD = 4            # forecast: wheat per harvested tile (the rest of 5-6 is sold)
ONGOING_EAGER = True       # pick tomato/strawberry as soon as they bear (held fruit decays past lifespan)
EAGER_UNTIL = 30           # animal products are collected as soon as they exist (all season: holding caps yields and sells into the late crash)
import os
ROUTE_BUDGET = float(os.environ.get("SUB52_ROUTE_BUDGET", 5.0))   # seconds, safety cap (the solver is bounded by evaluations)
PACE_OVERAGE = os.environ.get("SUB52_PACE_OVERAGE", "1") == "1"   # route budget from obs.remainingOverageTime (reactor farms timed out on day 21)
OVERAGE_RESERVE = 8.0
SAFE_OVT = float(os.environ.get("SUB52_SAFE_OVT", 30))   # below this remaining overage the router's wall-clock cap is its budget
HOLD = float(os.environ.get("SUB52_HOLD", 0.0))   # routing: cost per $-turn of premium cargo in pockets (routing.HOLD reads the same switch)
DROP_EVAL = os.environ.get("SUB52_DROP_EVAL", "0") == "1"   # routing models the courier trips (routing.DROP_V)
EVAL_RATE = int(os.environ.get("SUB52_EVAL_RATE", 60000))   # route evaluations per second of budget (0: wall-clock budget)
ROUTE_EVALS = int(os.environ.get("SUB52_ROUTE_EVALS", 120000))     # route evaluations per fleet size (tools/routebudget.py: 120k finds ~$45 cheaper fleets)
STOLE = object()
ROUTING = True             # daily VRP routes (routing.py) instead of greedy claims
OP_VALUE = {"FEED": 6, "WATER": 3, "HARVEST": 3, "CARE": 2, "PLANT": 2, "PLACE": 6, "BUILD": 3,
            "FERTILIZE": 1.5, "COLLECT_FERTILIZER": 1, "DIG": 1}
URGENT = 6
GUARD_FROM = 14            # runtime guard (see Farm.guard)
GUARD_FEED_ALL = 99        # off: one unfed night only costs the care bonus (sub 50 has ~120 a game)
DROP_FROM = 15             # from this hour units unload so the end-of-day drop stays under the shed cap
DROP_CAP = 85
DUE_FEED = 14              # VRP soft deadlines (turn): feeding, and stops that die tonight if skipped
DUE_DEADLY = 10
PICK_MARGIN = {"WHEAT": 2, "FERTILIZER": 1}   # spare inputs taken at the shed (mid-day insertions)
PACE = 0.45                # ops per unit-turn (the rest is walking), measured on local games
MAX_UNITS = int(os.environ.get("SUB52_MAX_UNITS", 14))   # 13th-16th units cost fib: $233, 377, 610, 987 a day (DSM runs 12)
SHIFT_END = int(os.environ.get("SUB52_SHIFT_END", 24))   # routes are planned to end before this turn (slack for execution drift)
FEED_HOUR = int(os.environ.get("SUB52_FEED_HOUR", 15))   # from this hour an unfed animal is urgent (its care bank dies unfed)
WATER_ALL = os.environ.get("SUB52_WATER_ALL", "1") == "1"
RESERVE_LEAD = int(os.environ.get("SUB52_RESERVE_LEAD", 5))   # tiles are reserved this many days before their event
BUILD_LEAD = int(os.environ.get("SUB52_BUILD_LEAD", 99))      # housing is built at most this many days before its event
FERT_SELL_UNTIL = int(os.environ.get("SUB52_FERT_SELL_UNTIL", 13))   # before this day all fertilizer is sold, none used
COURIER = int(os.environ.get("SUB52_COURIER", 800))   # a unit carrying premium goods worth this much walks them to the shed (sold that step)
PREMIUM = ("MELON", "STRAWBERRY", "MILK", "WOOL", "TOMATO", "EGG", "CARROT")
FILL_RESERVED = os.environ.get("SUB52_FILL_RESERVED", "1") == "1"   # reserved tiles 3+ days from their event grow wheat meanwhile  # water every growing plant daily (DSM: contiguous sweeps, ~48 WATER/day)
FERT_LEAD = int(os.environ.get("SUB52_FERT_LEAD", 1))       # days from placing an animal to selling its fertilizer (forecast)
CHEAP_UNITS = int(os.environ.get("SUB52_CHEAP_UNITS", 8))   # morning crew floor: hires this cheap (fib) are worth finishing early
SPEND_DOWN = os.environ.get("SUB52_SPEND_DOWN", "1") == "1"   # forecast keeps only the net shortfall (DSM ends day 0 at $2: feed is bought from the next morning's sales)
COURIER_CAP = int(os.environ.get("SUB52_COURIER_CAP", 0))   # cargo worth this much is delivered at once, even with premium harvests queued next (day-10 melons rode overnight)
PREMIUM_NEAR = tuple(c for c in os.environ.get("SUB52_PREMIUM_NEAR", "").split(",") if c)   # these crops take the tiles nearest the shed (delivery oracle: ~$1k per turn of latency)
NEAR_DIST = float(os.environ.get("SUB52_NEAR_DIST", 3))
PASS_DROP = tuple(float(x) for x in os.environ.get("SUB52_PASS_DROP", "").split(",") if x)   # (extra turns, $): premium cargo goes via the shed when the detour is small
COURIER_FINISH = os.environ.get("SUB52_COURIER_FINISH", "1") == "1"   # couriers first finish premium harvests queued next on their route
DUE_RIPE = os.environ.get("SUB52_DUE_RIPE", "1") == "1"   # ripe one-time premium crops (melon, decays from age 11) get a VRP deadline
IDLE_DROP = os.environ.get("SUB52_IDLE_DROP", "1") == "1"   # a unit with nothing to do carries its sellable goods to the shed (day 1: 3 of 5 fertilizer rode in pockets)
MELON_FERT = os.environ.get("SUB52_MELON_FERT", "0") == "1"   # melons are fertilized even while early fertilizer is sold (cap 6 at age 8, else 5 at harvest)
SHED_LAST = os.environ.get("SUB52_SHED_LAST", "0") == "1"   # a route that needs a shed pickup first works the stops it can already do (a coop build left ripe melons behind)
FEED_SKIP = float(os.environ.get("SUB52_FEED_SKIP", 2))   # skip feed+care on non-production days once producing, when product < K x (wheat + 2 ops) (DSM: cows CO--1 on alternate days)
SKIP_OP_COST = float(os.environ.get("SUB52_SKIP_OP_COST", 30))   # $ per unit-op at the margin (13th-14th hire ~ $233-377 a day / ~11 ops)
SPENT_DIG = int(os.environ.get("SUB52_SPENT_DIG", 0))   # up to this day, an ongoing crop past its last production is dug and replanted at once (DSM digs strawberries at age 16; we left them to rot: +32 tile-days)
FERT_BUY = os.environ.get("SUB52_FERT_BUY", "1") == "1"   # buy fertilizer for FERTILIZE / new filler plantings (DSM never buys; we bought $1.9k while selling our own)
FERT_KEEP = int(os.environ.get("SUB52_FERT_KEEP", 0))   # extra fertilizer held back from sale (tomorrow's new wheat/carrot plantings)
SKIP_EXEMPT = tuple(a for a in os.environ.get("SUB52_SKIP_EXEMPT", "").split(",") if a)   # animals always fed+cared (wool: skip halves sheep output)
_SKIP = {}                  # animal -> skip feed on non-production days (set each step from prices)
DUE_PREM = int(os.environ.get("SUB52_DUE_PREM", 0))   # premium harvests (ongoing crops, animal products) get this VRP deadline (we harvested strawberries at hour 15 and sold them into the hour-0 glut)
COURIER_DONE = int(os.environ.get("SUB52_COURIER_DONE", 0))   # premium cargo worth this much goes to the shed once the unit's route has no premium harvest left
RUSH_W = float(os.environ.get("SUB52_RUSH_W", 1.0))   # lateness weight of ripe one-time premium harvests (day-10 melon race: each melon sold moves the price ~$0.9)
MELON_COURIER = os.environ.get("SUB52_MELON_COURIER", "0") == "1"   # a unit carrying melons delivers them once its route has no melon harvest left
DUE_PLACE = int(os.environ.get("SUB52_DUE_PLACE", 0))   # housing builds + animal placements get this VRP deadline (day 0: one hand placed all 5 animals in series, the 3rd sheep slipped to day 1; DSM places all by hour 8)
PLACE_W = float(os.environ.get("SUB52_PLACE_W", 3))
OPEN_UNTIL = int(os.environ.get("SUB52_OPEN_UNTIL", 12))   # opening cash engine (PLAN.md §12): these apply before this day
OPEN_COURIER = int(os.environ.get("SUB52_OPEN_COURIER", 0))   # courier threshold in the opening (day-9 wool, $530 a pocket, rode to the hour-0 glut)
OPEN_SHEEP = os.environ.get("SUB52_OPEN_SHEEP", "0") == "1"   # sheep fed + cared daily in the opening (4 wool a cycle, not 3: the wool funds SW)
STRIKE = int(os.environ.get("SUB52_STRIKE", 0))   # melon strike: on the ripe day units run straight from the shed to ripe melons (up to this many each) and back, sold before the rival's crew (sub 58 sells from hour 10; first ~70 melons ~$240, the next ~70 ~$150)
STRIKE_UNTIL = int(os.environ.get("SUB52_STRIKE_UNTIL", 12))
STRIKE_CHAIN = int(os.environ.get("SUB52_STRIKE_CHAIN", 2))   # a unit's next strike tile is at most this far from its last one
DUE_RIPE_TURN = int(os.environ.get("SUB52_DUE_RIPE_TURN", 14))   # ripe-premium deadline (DSM sells day-10 melons from hour 9)
CHOOSE_DAYS = tuple(int(d) for d in os.environ.get("SUB52_CHOOSE", "").split(",") if d)   # shop-matched plan switch days (shops appear days 3, 6, 9)
REACTOR_MODE = int(os.environ.get("SUB52_REACTOR", "0"))   # 1: DSM's daily decisions from state + shops (reactor.py); 2: only their shop-specific part, added to the default plan
REACTOR = REACTOR_MODE > 0
REACTOR_FULL = tuple(k for k in os.environ.get("SUB52_REACTOR_FULL", "").split(",") if k)   # mode 2: kinds taken from the full daily prediction
FORESIGHT = int(os.environ.get("SUB52_FORESIGHT", 0))   # oracle: reactor sees this many future shops (needs SUB52_FUTURE_SHOPS)
REACTOR_NEG = os.environ.get("SUB52_REACTOR_NEG", "0") == "1"   # mode 2: negative shop reactions cancel pending base-plan events
REACTOR_KINDS = tuple(k for k in os.environ.get("SUB52_REACTOR_KINDS", "CARROT,GOOSE,TOMATO,SHEEP,COW,STRAWBERRY").split(",") if k)
LIBRARY_PATH = os.environ.get("SUB52_LIBRARY") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "plans.json")
LIBRARY_EXCLUDE = os.environ.get("SUB52_LIBRARY_EXCLUDE", "")   # evaluation: leave this episode's own plan out


def load_library():
    """[{shops, events, filler, money, team, ep}] - top-team plans keyed by their shop sequence."""
    try:
        import json
        with open(LIBRARY_PATH, encoding="utf-8") as fh:
            lib = json.load(fh)
        return [e for e in lib if not LIBRARY_EXCLUDE or e.get("ep") != LIBRARY_EXCLUDE]
    except Exception:
        return []


LIBRARY = load_library() if CHOOSE_DAYS else []

# Step-1 fidelity plan: melons + wheat filler + 6 geese.
PLAN = dict(
    events=[dict(day=0, type="crop", crop="MELON", n=12),
            dict(day=0, type="animal", kind="GOOSE", n=2),
            dict(day=4, type="animal", kind="GOOSE", n=2),
            dict(day=8, type="animal", kind="GOOSE", n=2),
            dict(day=8, type="land")],
    filler=dict(carrot_frac=0.0, last_day=26),
)


# Sub 50's farm (occupancy.py averages) executed by this agent: the labor-parity test.
PLAN_SUB50 = dict(
    events=[dict(day=0, type="crop", crop="MELON", n=12),
            dict(day=0, type="animal", kind="COW", n=2), dict(day=0, type="animal", kind="SHEEP", n=2),
            dict(day=3, type="animal", kind="COW", n=1), dict(day=4, type="animal", kind="COW", n=1),
            dict(day=5, type="crop", crop="STRAWBERRY", n=4), dict(day=6, type="land"),
            dict(day=6, type="crop", crop="STRAWBERRY", n=8), dict(day=7, type="crop", crop="STRAWBERRY", n=4),
            dict(day=7, type="animal", kind="COW", n=2), dict(day=8, type="crop", crop="STRAWBERRY", n=4),
            dict(day=8, type="animal", kind="COW", n=1), dict(day=8, type="animal", kind="SHEEP", n=1),
            dict(day=9, type="animal", kind="SHEEP", n=2), dict(day=11, type="land"),
            dict(day=11, type="crop", crop="STRAWBERRY", n=13), dict(day=11, type="animal", kind="SHEEP", n=3),
            dict(day=11, type="animal", kind="COW", n=1), dict(day=11, type="animal", kind="GOOSE", n=1)],
    filler=dict(carrot_frac=0.0, last_day=26),
)
# DSM's plan (top team, 12 replays): days 0-4 identical in every game; the continuation is its typical
# shop-free choice (with SUB52_CHOOSE the continuation comes from the shop-matched library plan instead).
_E = lambda d, t, w, n=1: dict(day=d, type=t, **({"kind": w} if t == "animal" else {"crop": w} if t == "crop" else {}), n=n)
PLAN_DSM = dict(
    events=[_E(0, "crop", "MELON", 6), _E(0, "animal", "COW", 2), _E(0, "animal", "SHEEP", 3),
            _E(1, "crop", "MELON", 4), _E(2, "crop", "STRAWBERRY", 4), _E(3, "crop", "STRAWBERRY", 5),
            _E(4, "crop", "STRAWBERRY", 1),
            dict(day=6, type="land"), _E(6, "crop", "STRAWBERRY", 10), _E(6, "animal", "COW", 5), _E(6, "animal", "GOOSE", 2),
            _E(7, "crop", "STRAWBERRY", 1), _E(7, "animal", "COW", 1), _E(8, "crop", "STRAWBERRY", 2), _E(8, "animal", "COW", 1),
            dict(day=9, type="land"), _E(9, "crop", "STRAWBERRY", 4), _E(9, "animal", "COW", 2), _E(9, "animal", "GOOSE", 2),
            _E(10, "crop", "STRAWBERRY", 2), _E(10, "animal", "GOOSE", 2), _E(11, "crop", "STRAWBERRY", 2), _E(11, "animal", "GOOSE", 1),
            _E(12, "crop", "STRAWBERRY", 3), _E(12, "crop", "TOMATO", 1), _E(13, "crop", "STRAWBERRY", 1)],
    filler=dict(carrot_frac=0.2, last_day=26),
)
# Reactor plan: only DSM's land timetable (NE day 6, SW day 9, SE day 10 in every game) is fixed; crop and
# animal events are added each morning by reactor.decide (carrots are predicted, so no carrot filler).
PLAN_REACTOR = dict(events=[dict(day=6, type="land"), dict(day=9, type="land"), dict(day=10, type="land")],
                    filler=dict(carrot_frac=0.0, last_day=26))
PLANS = {"fidelity": PLAN, "sub50": PLAN_SUB50, "dsm": PLAN_DSM, "reactor": PLAN_REACTOR}
PLAN = PLANS[os.environ.get("SUB52_DEFAULT_PLAN", "reactor" if REACTOR_MODE == 1 else "sub50")]   # PLAN.md §9.3: vs cha22 the tape's farm beats DSM's consensus plan by +$9.1k margin
if os.environ.get("SUB52_CARROT_FRAC"):   # share of the wheat/carrot filler planted as carrots
    PLAN = dict(PLAN, filler=dict(PLAN["filler"], carrot_frac=float(os.environ["SUB52_CARROT_FRAC"])))


def apply_theta(plan, theta):
    """Plan search (PLAN.md §11): m_<KIND> scales base crop/animal counts (rounded with carry, so totals
    track the scale), add_<KIND> adds n on day 0, shift moves base events after day 4 by whole days,
    ashift moves base animal events after day 0 (not before day 1),
    land = comma-free '6/11/0' land days (0 drops one), carrot = filler carrot share. Reactor gains
    (g_/f_) are read by reactor.py."""
    events, carry = [], {}
    shift = int(theta.get("shift", 0))
    for e in plan["events"]:
        e = dict(e)
        if e["type"] == "land":
            continue
        what = e.get("kind") or e.get("crop")
        m = theta.get("m_" + what, 1.0)
        v = carry.get(what, 0.0) + e["n"] * m
        e["n"] = int(v + 0.5)
        carry[what] = v - e["n"]
        if e["day"] > 4:
            e["day"] = max(5, e["day"] + shift)
        if e["type"] == "animal" and e["day"] > 0:          # ashift: herd tempo only
            e["day"] = max(1, e["day"] + int(theta.get("ashift", 0)))
        if e["n"] > 0:
            events.append(e)
    lands = [e["day"] for e in plan["events"] if e["type"] == "land"]
    if "land" in theta:
        lands = [int(d) for d in str(theta["land"]).split("/") if int(d) > 0]
    events += [dict(day=d, type="land") for d in lands]
    for k, v in theta.items():
        if k.startswith("add_") and int(v) > 0:
            what = k[4:]
            typ = "crop" if what in ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON") else "animal"
            events.append(dict(day=0, type=typ, n=int(v), **({"kind": what} if typ == "animal" else {"crop": what})))
    filler = dict(plan["filler"])
    if "carrot" in theta:
        filler["carrot_frac"] = float(theta["carrot"])
    return dict(plan, events=events, filler=filler)


def parse_theta(s):
    out = {}
    for kv in (x for x in s.split(",") if x):
        k, v = kv.split(":", 1)
        out[k] = v if k == "land" else float(v)
    return out


THETA = parse_theta(os.environ.get("SUB52_THETA", ""))   # 'm_COW:1.5,g_SHEEP:2,land:6/9/10' (e2e spec: THETA=a:1+b:2)
if THETA:
    PLAN = apply_theta(PLAN, THETA)


# --------------------------------------------------------------------------- helpers
def quadrant(x, y):
    return ("N" if y < 5 else "S") + ("W" if x < 5 else "E")


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def shed_dist(p):
    return min(dist(p, s) for s in SHED)


def step_toward(pos, target):
    x, y = pos
    tx, ty = target
    if x != tx:
        return "EAST" if tx > x else "WEST"
    if y != ty:
        return "SOUTH" if ty > y else "NORTH"
    return None


def fib(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def production_tonight(tile, day):
    """Units an ongoing crop or animal adds at the end of `day` (0 if none)."""
    if tile.get("kind") == "PLANT":
        seed, first, _, iv, cap, ongoing = CROPS[tile["crop"]]
        if not ongoing:
            return 0
        k = day + 1 - tile["planted_day"] - first
        if k < 0 or k % iv or k // iv + 1 > cap:
            return 0
        return 2 if tile.get("fertilized_until_day", -1) >= day else 1
    if tile.get("animal"):
        _, _, first, iv, cap, _ = ANIMALS[tile["animal"]]
        k = day + 1 - tile["placed_day"] - first
        if k < 0 or k % iv:
            return 0
        return 1 + (tile.get("pending_care_bonus", 0) or 0) + 1   # + today's care, if given
    return 0


def ongoing_left(tile, day):
    """Production nights of an ongoing crop still ahead (from tonight on)."""
    seed, first, _, iv, cap, _ = CROPS[tile["crop"]]
    n = 0
    for d in range(day, LAST_DAY + 1):
        k = d + 1 - tile["planted_day"] - first
        if k >= 0 and k % iv == 0 and k // iv + 1 <= cap:
            n += 1
    return n


def _sweep():
    """Tile visiting order: per quadrant (NW, NE, SE, SW), rows from the shed side outward,
    alternating direction (serpentine)."""
    out = []
    for qx, qy in ((0, 0), (5, 0), (5, 5), (0, 5)):
        rows = list(range(qy, qy + 5))
        cols = list(range(qx, qx + 5))
        if qy == 0:
            rows = rows[::-1]            # north quadrants: start at y=4 (next to the shed)
        if qx == 0:
            cols = cols[::-1]            # west quadrants: start at x=4
        for i, y in enumerate(rows):
            for x in (cols if i % 2 == 0 else cols[::-1]):
                out.append((x, y))
    return out


SWEEP = _sweep()


# --------------------------------------------------------------------------- care engine
def tile_ops(tile, day, hour, have_fert):
    """Ordered ops this tile still needs today, given its observed state."""
    if tile is None or tile == "LOCKED":
        return []
    kind = tile.get("kind")
    if kind == "WEED":
        return ["DIG"]
    ops = []
    if kind == "PLANT":
        crop = tile["crop"]
        seed, first, maxd, iv, cap, ongoing = CROPS[crop]
        age = day - tile["planted_day"]
        watered = tile.get("watered_today")
        fert_active = tile.get("fertilized_until_day", -1) >= day
        if ongoing:
            prod = production_tonight(tile, day)
            want_fert = prod and not fert_active and ongoing_left(tile, day) > 0
            if want_fert and have_fert and day < LAST_DAY:
                ops.append("FERTILIZE")
                fert_active = True
            need_water = (WATER_ALL or tile.get("consecutive_unwatered", 0) >= 1 or (prod and fert_active)) and day < LAST_DAY
            if need_water and not watered:
                ops.append("WATER")
            y = tile.get("yield_units", 0)
            nxt = production_tonight(tile, day)
            if SPENT_DIG and day <= SPENT_DIG and age >= first and ongoing_left(tile, day) == 0:
                return (["HARVEST"] if y > 0 else []) + ["DIG"]
            if y > 0 and (ONGOING_EAGER or y + nxt > cap or ongoing_left(tile, day) == 0 or day >= LAST_DAY
                          or tile.get("max_lifespan_step", -1) >= 0 and (day + 1) * 24 >= tile["max_lifespan_step"]):
                ops.append("HARVEST")
        else:
            target = HARVEST_AGE[crop]
            window = (maxd + 1) // 2
            if age == FERT_AGE[crop] and not fert_active and have_fert and age < target:
                ops.append("FERTILIZE")
            hold = tile.get("_hold", False)
            bonus = window <= age <= maxd and (age <= target or hold) and tile.get("yield_units", 0) < cap
            must = tile.get("consecutive_unwatered", 0) >= 1 and (age < target or hold)
            if (bonus or must or WATER_ALL and (age < target or hold)) and not watered and day < LAST_DAY:
                ops.append("WATER")
            if (age >= target and not hold) or (day >= LAST_DAY and age >= first):
                ops.append("HARVEST")
        return ops
    if tile.get("animal"):
        _, _, first, iv, cap, _ = ANIMALS[tile["animal"]]
        k0 = day + 1 - tile["placed_day"] - first
        if FEED_SKIP and _SKIP.get(tile["animal"]) and k0 > 0 and k0 % iv != 0 and not tile.get("fed_today")                 and tile.get("consecutive_unfed", 0) == 0 and day < LAST_DAY - 1:
            ops = ["COLLECT_FERTILIZER"] if tile.get("fertilizer_available") else []
            y = tile.get("yield_units", 0)
            if y > 0 and (y + 1 > cap or day < EAGER_UNTIL):
                ops.append("HARVEST")
            return ops
        if not tile.get("fed_today") and day < LAST_DAY:
            ops.append("FEED")
        if not tile.get("cared_today") and day < LAST_DAY:
            ops.append("CARE")
        if tile.get("fertilizer_available"):
            ops.append("COLLECT_FERTILIZER")
        y = tile.get("yield_units", 0)
        k = day + 1 - tile["placed_day"] - first
        nxt = (1 + (tile.get("pending_care_bonus", 0) or 0) + 1) if (k >= 0 and k % iv == 0) else 0
        if y > 0 and (y + nxt > cap or day >= LAST_DAY or day < EAGER_UNTIL):
            ops.append("HARVEST")
        return ops
    return []


def next_op(ops, tile, inv, seeds_left):
    """First op of `ops` a unit holding `inv` can execute on `tile` now, following the tile's state
    through the sequence (a WATER after a PLANT only counts if the PLANT can happen)."""
    kind = tile.get("kind") if isinstance(tile, dict) else None
    plant = kind == "PLANT"
    watered = plant and tile.get("watered_today")
    empty = tile is None
    for op in ops:
        if op == "FEED":
            if inv.get("WHEAT", 0) > 0:
                return op
        elif op == "FERTILIZE":
            if inv.get("FERTILIZER", 0) > 0 and plant:
                return op
        elif op.startswith("PLACE:"):
            if inv.get(op[6:], 0) > 0 and kind == ANIMALS[op[6:]][1] and not tile.get("animal"):
                return op
        elif op.startswith("PLANT:"):
            if empty and seeds_left.get(op[6:], 0) > 0:
                return op
        elif op == "WATER":
            if plant and not watered:
                return op
        elif op.startswith("BUILD_"):
            if empty:
                return op
        elif op == "HARVEST":
            if isinstance(tile, dict) and tile.get("yield_units", 0) > 0:
                return op
        else:
            return op
    return None


def stop_need(ops):
    """Inputs a tile's ops consume."""
    need = {}
    for op in ops:
        k = "WHEAT" if op == "FEED" else "FERTILIZER" if op == "FERTILIZE" else op[6:] if op.startswith("PLACE:") else None
        if k:
            need[k] = need.get(k, 0) + 1
    return need


def stop_gain(tile, ops):
    """Inputs a tile's ops hand to the unit: collected fertilizer, harvested wheat."""
    gain = {}
    if "COLLECT_FERTILIZER" in ops:
        gain["FERTILIZER"] = 1
    if "HARVEST" in ops and isinstance(tile, dict) and tile.get("crop") == "WHEAT":
        gain["WHEAT"] = tile.get("yield_units", 0)
    return gain


def urgency(tile, ops, hour):
    """2 = dies tonight if skipped; 1 = mandatory today and the day is running out; else 0."""
    if not isinstance(tile, dict):
        return 0
    if tile.get("animal") and "FEED" in ops:
        if tile.get("consecutive_unfed", 0) >= 1:
            return 2
        return 1 if hour >= FEED_HOUR else 0
    if tile.get("kind") == "PLANT" and "WATER" in ops and tile.get("consecutive_unwatered", 0) >= 1:
        return 2 if hour >= 10 else 1
    return 0


# --------------------------------------------------------------------------- agent state
class Farm:
    def __init__(self, plan):
        self.plan = dict(plan, events=sorted(plan["events"], key=lambda e: e["day"]))
        self.reserved = {}         # (x,y) -> ('animal', kind) | ('crop', crop) reserved for an event
        self.event_reserved = {}   # event index -> total tiles assigned, including completed ones
        self.claims = {}           # unit index -> (x,y)
        self.buying_seeds = False
        self.hold_day, self.holds = -1, set()
        self.zone_key, self.zone_of, self.segment = (None, 0), {}, {}
        self.droppers = set()
        self.topups = {}
        self.target = {}
        self.routes, self.route_n, self.route_key = {}, 1, (-1, -1, 0)
        self.buy_key, self.buy_plan = None, []
        self.dropping = set()
        self.couriers = set()
        self.strike_tiles, self.strike_tiles_n = set(), 0
        self.strike, self.strike_on = {}, False    # unit -> melon tiles still to harvest; strike running today
        self._why, self._target, self._last_move, self._last_target = "other", None, {}, {}
        self.day = -1
        self.chosen_day = -1
        self.reacted_day, self.react_acc, self.react_shops = -1, {}, 0
        self._px = {}
        self.react_acc_full = {}
        self.log = {"hires": [0] * 30, "ops": [0] * 30, "moves": [0] * 30, "idle": [0] * 30, "by_op": [dict() for _ in range(30)]}

    # ---- daily manager ------------------------------------------------------
    def new_day(self, obs):
        self.day = obs["day"]
        self.claims = {}
        self.strike, self.strike_on = {}, False

    def events_on(self, day, typ=None):
        return [e for e in self.plan["events"] if e["day"] == day and (typ is None or e["type"] == typ)]

    def free_tiles(self, farm, horizon_day):
        """Tiles that are empty now or hold a filler crop harvested by horizon_day, unreserved."""
        out = []
        for y in range(BOARD):
            for x in range(BOARD):
                if (x, y) in self.reserved:
                    continue
                t = farm["tiles"][y][x]
                if t is None:
                    out.append((x, y))
                elif isinstance(t, dict) and t.get("kind") == "PLANT" and t["crop"] in ("WHEAT", "CARROT") \
                        and t["planted_day"] + HARVEST_AGE[t["crop"]] <= horizon_day:
                    out.append((x, y))
        return out

    def choose_plan(self, obs):
        """Shop-matched plan: the library plan whose shop prefix equals ours (as a multiset of the
        first k shops, then the longest common prefix) with the highest money supplies every event
        from today on. Past events keep their indices; future reservations are rebooked."""
        day = obs["day"]
        shops = list(obs["town"]["unlocked_shops"])
        if not LIBRARY or not shops:
            return
        def score(e):
            k = len(shops)
            same = sorted(e["shops"][:k]) == sorted(shops)
            pre = 0
            for a, b in zip(e["shops"], shops):
                if a != b:
                    break
                pre += 1
            common = sum(min(e["shops"][:k].count(x), shops.count(x)) for x in set(shops))
            return (same, common, pre, e.get("money", 0))
        best = max(LIBRARY, key=score)
        past = [e for e in self.plan["events"] if e["day"] < day]
        keep = len(past)
        if [e for e in self.plan["events"][:keep]] != past:
            return                                  # events not day-sorted: keep the plan
        self.plan = dict(events=past + [dict(e) for e in best["events"] if e["day"] >= day],
                         filler=dict(best.get("filler") or self.plan["filler"]))
        for i in list(self.event_reserved):
            if i >= keep:
                del self.event_reserved[i]
        for q, r in list(self.reserved.items()):
            if r[2] >= day:
                del self.reserved[q]
        self.log.setdefault("chosen", []).append((day, best.get("team"), best.get("ep"), best["shops"][:len(shops)]))

    def react(self, obs):
        """Reactor morning: unbooked remainders of past crop/animal events are dropped (today's
        prediction already sees the state they left), then today's predicted events are appended."""
        import reactor
        day = obs["day"]
        for i, e in enumerate(self.plan["events"]):
            if e["type"] in ("crop", "animal") and e["day"] < day and (REACTOR_MODE == 1 or e.get("src") == "r"):
                e["n"] = min(e["n"], self.event_reserved.get(i, 0))
        if REACTOR_MODE == 2:
            if REACTOR_FULL:                         # these kinds follow DSM's full daily decision
                full, _ = reactor.decide(obs, self.react_acc_full)
                for typ, what, n in full:
                    if what in REACTOR_FULL:
                        self.plan["events"].append(dict(day=day, type=typ, n=n, src="r", **({"kind": what} if typ == "animal" else {"crop": what})))
                        self.log.setdefault("react", []).append((day, [(day, what, n)]))
            shops = list(obs["town"]["unlocked_shops"])
            if FORESIGHT:                            # oracle: the next FORESIGHT shops are known early (CRN worlds)
                future = [x for x in os.environ.get("SUB52_FUTURE_SHOPS", "").split(",") if x]
                shops = shops + future[len(shops):len(shops) + FORESIGHT]
            k = len(shops)
            if k <= self.react_shops:
                return
            self.react_shops = k                     # react once per shop reveal, for the next days
            if FORESIGHT:
                obs = dict(obs, town=dict(obs["town"], unlocked_shops=shops))
            new, pred = reactor.decide_delta(obs, self.react_acc, tuple(x for x in REACTOR_KINDS if x not in REACTOR_FULL), REACTOR_NEG)
            for d, typ, what, n in [e for e in new if e[3] < 0]:
                self.cancel(d, typ, what, -n)
            new = [e for e in new if e[3] > 0]
        else:
            new, pred = reactor.decide(obs, self.react_acc)
            new = [(day, typ, what, n) for typ, what, n in new]
        for d, typ, what, n in new:
            self.plan["events"].append(dict(day=d, type=typ, n=n, src="r", **({"kind": what} if typ == "animal" else {"crop": what})))
        self.log.setdefault("react", []).append((day, [(d, w, n) for d, _, w, n in new]))

    def takeover(self, obs):
        """Taking over a farm another agent ran until today (hybrid runs): the plan's past events are
        done, bought quadrants count as its first land events, and only shops revealed from now are
        reacted to."""
        day, farm = obs["day"], obs["farms"][obs["player"]]
        ev = [e for e in self.plan["events"] if e["day"] >= day and e["type"] != "land"]
        lands = [e for e in self.plan["events"] if e["type"] == "land" and e["day"] >= day]
        done = [dict(day=-1, type="land") for _ in range(len(farm["unlocked_quadrants"]) - 1)]
        self.plan["events"] = sorted(done + lands + ev, key=lambda e: e["day"])
        self.react_shops = max(0, len(obs["town"]["unlocked_shops"]) - 1)

    def cancel(self, day, typ, what, n):
        """Remove up to n not-yet-done units of pending base-plan events (today, then the soonest ahead)."""
        key = "kind" if typ == "animal" else "crop"
        for i, e in sorted(enumerate(self.plan["events"]), key=lambda ie: ie[1]["day"]):
            if n <= 0:
                break
            if e["type"] != typ or e.get(key) != what or e["day"] < day or e.get("src") == "r" or e["day"] > day + RESERVE_LEAD:
                continue
            k = min(n, e["n"])
            e["n"] -= k; n -= k
            extra = self.event_reserved.get(i, 0) - e["n"]
            for q, r in list(self.reserved.items()):
                if extra <= 0:
                    break
                if r[0] == typ and r[1] == what and r[2] == e["day"]:
                    del self.reserved[q]; extra -= 1
                    self.event_reserved[i] -= 1
        self.log.setdefault("cancel", []).append((day, what, n))

    def reserve(self, obs, farm):
        """Reserve available tiles for due and upcoming events, retrying any unassigned remainder.
        Completed reservations count toward their event so they are never booked twice."""
        day = obs["day"]
        for p, (typ, what, eday) in list(self.reserved.items()):
            t = farm["tiles"][p[1]][p[0]]
            if typ == "crop" and isinstance(t, dict) and t.get("kind") == "PLANT" \
                    and t["crop"] == what and t["planted_day"] >= eday:
                del self.reserved[p]
            elif typ == "animal" and isinstance(t, dict) and t.get("animal") == what:
                del self.reserved[p]
        for i, e in sorted(enumerate(self.plan["events"]), key=lambda item: item[1]["day"]):
            if e["type"] not in ("animal", "crop") or e["day"] > day + RESERVE_LEAD:
                continue
            remaining = e["n"] - self.event_reserved.get(i, 0)
            if remaining <= 0:
                continue
            horizon = max(day, e["day"])
            unlocked_then = self.unlocked_by(farm, horizon)
            cands = [p for p in self.free_tiles(farm, horizon) if quadrant(*p) in unlocked_then]
            if e["type"] == "animal":
                cands.sort(key=lambda p: (shed_dist(p), p))
                struct = ANIMALS[e["kind"]][1]
                ready = sorted(((x, y) for y in range(BOARD) for x in range(BOARD)
                                if (x, y) not in self.reserved and isinstance(farm["tiles"][y][x], dict)
                                and farm["tiles"][y][x].get("kind") == struct and not farm["tiles"][y][x].get("animal")),
                               key=lambda p: (shed_dist(p), p)) if CHOOSE_DAYS or REACTOR else []
                cands = ready + cands                 # housing left empty (e.g. by a plan switch) first
            elif PREMIUM_NEAR and e["crop"] in PREMIUM_NEAR:
                cands.sort(key=lambda p: (abs(shed_dist(p) - NEAR_DIST), p))   # DSM: melons ~3.5 from the shed, animals take ring 1
            else:
                cands.sort(key=lambda p: (-shed_dist(p), p))
            assigned = cands[:remaining]
            for p in assigned:
                self.reserved[p] = (e["type"], e.get("kind") or e.get("crop"), e["day"])
            self.event_reserved[i] = self.event_reserved.get(i, 0) + len(assigned)

    def pending_land(self, farm):
        """Land events not yet reflected in the unlocked quadrants (the i-th land event buys quadrant i+1)."""
        lands = sorted((e for e in self.plan["events"] if e["type"] == "land"), key=lambda e: e["day"])
        return lands[len(farm["unlocked_quadrants"]) - 1:]

    def unlocked_by(self, farm, day):
        q = set(farm["unlocked_quadrants"])
        k = len(q) - 1
        for e in self.pending_land(farm):
            if e["day"] <= day and k < 3:
                q.add(LAND_ORDER[k]); k += 1
        return q

    # ---- what today needs -----------------------------------------------------
    def smooth(self, farm, day):
        """Per day, allow about filler_tiles/3.4 wheat/carrot harvests; the rest wait to age 4
        (yield 6 instead of 5), which de-synchronises cycles and flattens the daily labor load."""
        if self.hold_day == day:
            return
        self.hold_day, self.holds = day, set()
        filler, due = 0, []
        for y in range(BOARD):
            for x in range(BOARD):
                t = farm["tiles"][y][x]
                if isinstance(t, dict) and t.get("kind") == "PLANT" and t["crop"] in ("WHEAT", "CARROT"):
                    filler += 1
                    age = day - t["planted_day"]
                    if age == HARVEST_AGE[t["crop"]] and t["crop"] == "WHEAT":
                        due.append(((x * 7 + y * 3 + day) % 11, (x, y)))
        quota = math.ceil(filler / 3.4)
        must = sum(1 for y in range(BOARD) for x in range(BOARD)
                   if isinstance(farm["tiles"][y][x], dict) and farm["tiles"][y][x].get("kind") == "PLANT"
                   and farm["tiles"][y][x]["crop"] == "WHEAT" and day - farm["tiles"][y][x]["planted_day"] >= 4)
        allow = max(0, quota - must)
        if day < LAST_DAY - 1:
            for _, p in sorted(due)[allow:]:
                self.holds.add(p)

    def prune_plants(self, jobs, farm, seeds_avail):
        """Keep PLANT ops only up to the seeds available (planned crop events before filler)."""
        left = dict(seeds_avail)
        order = sorted(jobs, key=lambda p: (0 if self.reserved.get(p, ("",))[0] == "crop" else 1, SWEEP.index(p)))
        for p in order:
            ops = jobs[p]
            for i, op in enumerate(ops):
                if op.startswith("PLANT:"):
                    c = op[6:]
                    if left.get(c, 0) > 0:
                        left[c] -= 1
                    else:
                        jobs[p] = ops[:i]          # the WATER after an impossible PLANT goes too
                    break
            if not jobs[p]:
                del jobs[p]
        return jobs

    def jobs(self, obs, farm, private):
        """{(x,y): [ops]} for every tile with work today (care + planting + builds)."""
        day, hour = obs["day"], obs["hour"]
        if FEED_SKIP:
            px = obs["market"]["prices"]
            for a, row in ANIMALS.items():
                _SKIP[a] = a not in SKIP_EXEMPT and not (OPEN_SHEEP and a == "SHEEP" and day < OPEN_UNTIL) and px.get(row[5], 0) * SALE_HAIRCUT < FEED_SKIP * (px.get("WHEAT", 0) + 2 * SKIP_OP_COST)
        self.smooth(farm, day)
        for p in self.holds:
            t = farm["tiles"][p[1]][p[0]]
            if isinstance(t, dict):
                t["_hold"] = True
        have_fert = private["shed"].get("FERTILIZER", 0) + sum(i.get("FERTILIZER", 0) for i in private["inventories"]) > 0
        have_any = have_fert
        if day < FERT_SELL_UNTIL:
            have_fert = False              # early fertilizer is worth more sold (~$90) than on a crop
        jobs = {}
        for y in range(BOARD):
            for x in range(BOARD):
                t = farm["tiles"][y][x]
                melon = MELON_FERT and isinstance(t, dict) and t.get("crop") == "MELON"
                ops = tile_ops(t, day, hour, have_any if melon else have_fert)
                res = self.reserved.get((x, y))
                empty_after = t is None or (ops and ops[-1] == "HARVEST" and isinstance(t, dict)
                                            and t.get("kind") == "PLANT" and not CROPS[t["crop"]][5])                     or (SPENT_DIG and ops and ops[-1] == "DIG")
                if empty_after and t != "LOCKED" and quadrant(x, y) in farm["unlocked_quadrants"]:
                    fill = FILL_RESERVED and res and res[2] - day >= 3 and day <= self.plan["filler"]["last_day"]
                    if res and res[0] == "animal" and not fill:
                        # Keep preparing housing for later batches once this animal program starts.
                        # Purchases remain gated by the reservation's actual date in morning_buys.
                        if self.animal_started(day, res[1]) and res[2] <= day + BUILD_LEAD:
                            ops = ops + ["BUILD_" + ANIMALS[res[1]][1], "PLACE:" + res[1]]
                    elif res and res[0] == "crop" and not fill:
                        if res[2] <= day:
                            ops = ops + ["PLANT:" + res[1], "WATER"]
                    elif day <= self.plan["filler"]["last_day"]:
                        # a tile reserved for an event 3+ days away grows one wheat cycle first
                        ops = ops + ["PLANT:" + self.filler_crop(x, y), "WATER"]
                if isinstance(t, dict) and t.get("kind") in ("COOP", "PASTURE") and not t.get("animal") and res \
                        and self.animal_started(day, res[1]):
                    ops = ops + ["PLACE:" + res[1]]
                if ops:
                    jobs[(x, y)] = ops
        return jobs

    def animal_started(self, day, kind):
        return any(e["type"] == "animal" and e["kind"] == kind and e["day"] <= day
                   for e in self.plan["events"])

    def filler_crop(self, x, y):
        f = self.plan["filler"]["carrot_frac"]
        return "CARROT" if f > 0 and ((x * 7 + y * 3) % 10) < f * 10 else "WHEAT"

    # ---- market ---------------------------------------------------------------
    def market(self, obs, farm, private, jobs, actions=()):
        day, hour = obs["day"], obs["hour"]
        money = farm["money"]
        shed = dict(private["shed"])
        # goods units put into the shed this turn are in it before the market runs: sell them now
        invs = private["inventories"]
        for u, a in enumerate(actions):
            inv = invs[u] if u < len(invs) else {}
            if a and a[0] == "DROP":
                for k, n in inv.items():
                    if k in PRODUCTS:
                        shed[k] = shed.get(k, 0) + n
            elif a and a[0] == "PLACE" and len(a) > 2 and a[1] in PRODUCTS:
                shed[a[1]] = shed.get(a[1], 0) + a[2]
        animals = sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict) and t.get("animal"))
        animals += sum(1 for r in self.reserved.values() if r[0] == "animal" and r[2] <= day)
        today_fert = sum(1 for ops in jobs.values() if "FERTILIZE" in ops)             - sum(i.get("FERTILIZER", 0) for i in private["inventories"])
        keep = {"WHEAT": animals + 2,              # one day of feed (more fills the 100-item shed)           # today's pending FERTILIZE ops too (else bought, sold, rebought)
                "FERTILIZER": max(0, today_fert) + self.fert_need(farm, day + 1) + FERT_KEEP if day + 1 >= FERT_SELL_UNTIL
                else max(0, today_fert) + self.melon_fert_need(farm, day + 1) if MELON_FERT else 0}
        sells = []
        for it in PRODUCTS:
            q = shed.get(it, 0) - keep.get(it, 0)
            if day >= LAST_DAY and obs["step"] >= 700:
                q = shed.get(it, 0)
            px = obs["market"]["prices"].get(it, 0)
            if q > 0 and px > 1:
                sells.append((q * px, ["SELL", it, q]))
        sells = [o for _, o in sorted(sells, reverse=True)]           # everything, every hour
        money += sum(o[2] * obs["market"]["prices"][o[1]] * 0.9 for o in sells)
        buys = list(self.buy_plan)
        spent = 0.0
        for o in buys:
            if o[0] == "BUY_LAND":
                spent += LAND_PRICE[len(farm["unlocked_quadrants"]) - 1]
            elif o[0] == "BUY_ANIMAL":
                spent += ANIMALS[o[1]][0] * o[2]
            elif o[0] == "BUY_SEED":
                spent += CROPS[o[1]][0] * o[2]
            elif o[0] == "BUY_PRODUCT":
                spent += (obs["market"]["prices"][o[1]] + 2) * o[2]
        hires = self.hire_orders(obs, farm, private, jobs, money - spent, 10 - min(2, len(sells)) - min(1, len(buys)))
        orders = sells[:4] + hires + buys + sells[4:]
        return orders[:10]

    def melon_fert_need(self, farm, day):
        return sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict) and t.get("crop") == "MELON"
                   and "FERTILIZE" in tile_ops(t, day, 0, True))

    def fert_need(self, farm, day):
        n = 0
        for row in farm["tiles"]:
            for t in row:
                if isinstance(t, dict) and t.get("kind") == "PLANT":
                    ops = tile_ops(t, day, 0, True)
                    n += "FERTILIZE" in ops
        return n

    def income_on(self, obs, farm, d):
        """Expected sales on day d (> today) from what the farm holds now. Harvests reach the shed at
        the end of the day and sell the next morning: fertilizer made on night d-2, animal products
        made on night d-2 (collected at once before EAGER_UNTIL), one-time crops harvested on d-1,
        less the fertilizer our own crops use on day d-1."""
        px = obs["market"]["prices"]
        inc = -SALE_HAIRCUT * px["FERTILIZER"] * self.fert_need(farm, d - 1)
        for row in farm["tiles"]:
            for t in row:
                if not isinstance(t, dict):
                    continue
                if t.get("animal"):
                    _, _, first, iv, cap, prod = ANIMALS[t["animal"]]
                    if d - t["placed_day"] >= FERT_LEAD:
                        inc += SALE_HAIRCUT * px["FERTILIZER"]
                    k = d - 1 - t["placed_day"] - first
                    if k >= 0 and k % iv == 0 and d - 2 < EAGER_UNTIL:
                        inc += SALE_HAIRCUT * px[prod] * min(cap, 1 + iv)   # base 1 + banked care
                elif t.get("kind") == "PLANT":
                    c = t["crop"]
                    _, first, _, iv, cap, ongoing = CROPS[c]
                    if ongoing:
                        k = d - t["planted_day"] - first
                        if k >= 0 and k % iv == 0 and k // iv + 1 <= cap:
                            inc += SALE_HAIRCUT * px[c]
                    elif c != "WHEAT" and d - 1 - t["planted_day"] == HARVEST_AGE[c]:
                        inc += SALE_HAIRCUT * px[c] * EXPECT_YIELD[c]
        return inc

    def forecast(self, obs, farm, private, hands, wheat_bought=0):
        """Cash to hold back today: the worst cumulative shortfall over the next FORECAST_DAYS days
        of labor (`hands` hires a day) and bought feed (wheat stock and our own wheat harvests
        first) against the income the farm will make. At least the first day's cost is kept."""
        day = obs["day"]
        px = obs["market"]["prices"]
        animals = sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict) and t.get("animal"))
        arriving = sum(1 for r in self.reserved.values() if r[0] == "animal" and r[2] <= day)
        animals += arriving
        wheat = private["shed"].get("WHEAT", 0) + sum(i.get("WHEAT", 0) for i in private["inventories"]) + wheat_bought
        wheat -= sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict) and t.get("animal")
                     and not t.get("fed_today")) + arriving          # today's feeding comes first
        wheat = max(0, wheat)
        labor = sum(fib(k) for k in range(max(0, hands)))
        run, worst = 0.0, None
        for d in range(day + 1, min(LAST_DAY, day + FORECAST_DAYS) + 1):
            wheat += WHEAT_YIELD * sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict)
                                       and t.get("kind") == "PLANT" and t["crop"] == "WHEAT"
                                       and d - 1 - t["planted_day"] == HARVEST_AGE["WHEAT"])
            buy = max(0, animals - wheat)
            wheat = max(0, wheat - animals)
            cost = labor + buy * (px["WHEAT"] + 2)
            fert = arriving * SALE_HAIRCUT * px["FERTILIZER"] if d >= day + FERT_LEAD else 0.0   # placed today
            run += cost - self.income_on(obs, farm, d) - fert
            worst = max((0.0 if SPEND_DOWN else cost) if worst is None else worst, run)
        return worst or 0.0

    def morning_buys(self, obs, farm, private, jobs, money):
        """This hour's buys. Held back: today's remaining hires, feed, and the forecast shortfall
        of the next days. The rest goes to the plan's due events in plan order (land, animals,
        planned crop seeds), then fertilizer, then filler seeds."""
        day, hour = obs["day"], obs["hour"]
        px = obs["market"]["prices"]
        hands = len(farm.get("hands") or [])
        if hour == 0:
            need_units = self.units_needed(obs, farm, private, jobs)
        elif hour <= 3:
            need_units = max(1 + hands, self.route_n)
        else:
            need_units = 1 + hands
        h0 = farm.get("hires_today", 0)
        money -= sum(fib(h0 + k) for k in range(max(0, need_units - 1 - hands)))
        orders = []
        held = lambda k: private["shed"].get(k, 0) + sum(i.get(k, 0) for i in private["inventories"])
        # feed wheat for every animal alive or due today
        animals = sum(1 for row in farm["tiles"] for t in row if isinstance(t, dict) and t.get("animal"))
        animals += sum(1 for r in self.reserved.values() if r[0] == "animal" and r[2] <= day)
        feed = 0
        if held("WHEAT") < animals:
            wpx = px["WHEAT"] + 2
            feed = min(animals - held("WHEAT"), int(max(0, money) // wpx))
            if feed > 0:
                orders.append(["BUY_PRODUCT", "WHEAT", feed]); money -= feed * wpx
        spare = money - self.forecast(obs, farm, private, need_units - 1, feed) - CASH_FLOOR
        # the plan's due events, oldest first (retried until they happen)
        planned = {}
        for p, ops in jobs.items():
            r = self.reserved.get(p)
            if r and r[0] == "crop":
                for op in ops:
                    if op.startswith("PLANT:"):
                        planned[op[6:]] = planned.get(op[6:], 0) + 1
        seeds = dict(private["seeds"])
        land = self.pending_land(farm)
        bought = {}
        for e in sorted(self.plan["events"], key=lambda e: e["day"]):
            if e["day"] > day:
                break
            if e["type"] == "land":
                k = len(farm["unlocked_quadrants"]) - 1
                if land and e is land[0] and k < 3 and "LAND" not in bought:
                    if spare < LAND_PRICE[k]:
                        break                     # later events wait for the land (plan order)
                    orders.append(["BUY_LAND"]); spare -= LAND_PRICE[k]; bought["LAND"] = 1
            elif e["type"] == "animal":
                a = e["kind"]
                waiting = sum(1 for r in self.reserved.values() if r[0] == "animal" and r[1] == a and r[2] <= day)
                n = min(waiting - held(a) - bought.get(a, 0), int(max(0, spare) // ANIMALS[a][0]))
                if n > 0:
                    orders.append(["BUY_ANIMAL", a, n]); spare -= n * ANIMALS[a][0]
                    bought[a] = bought.get(a, 0) + n
            elif e["type"] == "crop":
                c = e["crop"]
                n = min(planned.get(c, 0) - seeds.get(c, 0), int(max(0, spare) // CROPS[c][0]))
                if n > 0:
                    orders.append(["BUY_SEED", c, n]); spare -= n * CROPS[c][0]
                    seeds[c] = seeds.get(c, 0) + n
        # fertilizer for today's FERTILIZE ops, bought while it pays (+2 wheat per application)
        want = sum(1 for ops in jobs.values() if "FERTILIZE" in ops) + sum(
            1 for ops in jobs.values() for op in ops if op in ("PLANT:WHEAT", "PLANT:CARROT")) // 2
        fpx = px["FERTILIZER"] + 1
        if FERT_BUY and fpx < 2 * px["WHEAT"] and want > held("FERTILIZER") and day >= FERT_SELL_UNTIL:
            n = min(want - held("FERTILIZER"), int(max(0, spare - 200) // fpx))
            if n > 0:
                orders.append(["BUY_PRODUCT", "FERTILIZER", n]); spare -= n * fpx
        # filler seeds for the remaining plantings
        need = {}
        for ops in jobs.values():
            for op in ops:
                if op.startswith("PLANT:"):
                    need[op[6:]] = need.get(op[6:], 0) + 1
        for c in ("WHEAT", "CARROT"):
            n = min(need.get(c, 0) - seeds.get(c, 0), int(max(0, spare) // CROPS[c][0]))
            if n > 0:
                orders.append(["BUY_SEED", c, n]); spare -= n * CROPS[c][0]
        return orders

    def load(self, farm, private, jobs):
        """Remaining doable ops today (planned plantings count at hour 0, when their seeds are bought)."""
        seeds = dict(private["seeds"])
        n_ops = 0
        for p, ops in jobs.items():
            for op in ops:
                if op.startswith("PLANT:"):
                    c = op[6:]
                    if seeds.get(c, 0) <= 0 and not self.buying_seeds:
                        continue
                    seeds[c] = seeds.get(c, 0) - 1
                n_ops += 1
        return n_ops

    def pace(self, day):
        """Ops per unit-turn measured today (default 0.45 before enough evidence)."""
        ops, moves = self.log["ops"][day], self.log["moves"][day]
        return max(0.3, min(0.7, ops / (ops + moves))) if ops + moves >= 40 else PACE

    def units_needed(self, obs, farm, private, jobs):
        self.buying_seeds = obs["hour"] == 0
        left = 23 - obs["hour"] - (2 if obs["hour"] == 0 else 0)
        return max(1, math.ceil(self.load(farm, private, jobs) / max(1.0, left * self.pace(obs["day"]))))

    def hire_orders(self, obs, farm, private, jobs, money, slots):
        """Hire so the remaining ops fit the remaining unit-turns at today's measured pace."""
        hour = obs["hour"]
        if hour > 16 or slots <= 0:
            return []
        units = 1 + len(farm.get("hands") or [])
        if ROUTING:
            if hour > 3:
                return []
            need = self.route_n
            if STRIKE and self.strike_tiles_n:
                need = max(need, min(MAX_UNITS, 1 + math.ceil(self.strike_tiles_n / STRIKE)))
        elif hour == 0:
            need = min(MAX_UNITS, self.units_needed(obs, farm, private, jobs))
            self.log.setdefault("load0", [0] * 30)[obs["day"]] = self.load(farm, private, jobs)
            self.target[obs["day"]] = need
        elif hour <= 3 and units < self.target.get(obs["day"], 0):
            need = self.target[obs["day"]]                # finish the morning target (order slots)
        else:
            # top-ups: from hour 6, at most 2 a day, only if remaining ops clearly exceed capacity
            if hour < 6 or self.topups.get(obs["day"], 0) >= 2:
                return []
            cap = units * (23 - hour) * self.pace(obs["day"])
            if self.load(farm, private, jobs) <= 1.2 * cap:
                return []
            need = units + 1
            self.topups[obs["day"]] = self.topups.get(obs["day"], 0) + 1
        out = []
        hires = farm.get("hires_today", 0)
        while units < need and len(out) < slots and money >= fib(hires) + HIRE_MARGIN:
            money -= fib(hires); hires += 1; units += 1
            out.append(["HIRE"])
        if units < need and len(out) < slots:                  # hires the plan wanted but cash blocked
            short = self.log.setdefault("hire_short", [0] * 30)
            short[obs["day"]] = max(short[obs["day"]], need - units)
        self.log["hires"][obs["day"]] += len(out)
        return out

    # ---- router ---------------------------------------------------------------
    # ---- VRP routes --------------------------------------------------------------
    def stops_for(self, farm, jobs, hour):
        stops = []
        for p, ops in jobs.items():
            t = farm["tiles"][p[1]][p[0]]
            need = {}
            val = 0.0
            for op in ops:
                base = op.split(":")[0]
                if base.startswith("BUILD_"):
                    base = "BUILD"
                val += OP_VALUE.get(base, 1)
                if op == "FEED":
                    need["WHEAT"] = need.get("WHEAT", 0) + 1
                elif op == "FERTILIZE":
                    need["FERTILIZER"] = need.get("FERTILIZER", 0) + 1
                elif op.startswith("PLACE:"):
                    need[op[6:]] = need.get(op[6:], 0) + 1
            val += 20 * urgency(t, ops, hour)
            due, w = None, 1.0
            if isinstance(t, dict) and (t.get("consecutive_unfed", 0) >= 1 and "FEED" in ops
                                        or t.get("consecutive_unwatered", 0) >= 1 and "WATER" in ops):
                due = DUE_DEADLY
            elif DUE_PLACE and any(op.startswith("PLACE:") for op in ops):
                due, w = DUE_PLACE, PLACE_W
            elif "FEED" in ops:
                due = DUE_FEED
            elif DUE_RIPE and "HARVEST" in ops and isinstance(t, dict) and t.get("kind") == "PLANT"                     and t["crop"] in PREMIUM and not CROPS[t["crop"]][5]:
                due = DUE_RIPE_TURN
                w = RUSH_W
            elif DUE_PREM and "HARVEST" in ops and isinstance(t, dict) and (
                    t.get("kind") == "PLANT" and t["crop"] in PREMIUM or t.get("animal")):
                due = DUE_PREM
            cargo = 0.0
            if (HOLD or DROP_EVAL) and "HARVEST" in ops and isinstance(t, dict):
                prod = t.get("crop") if t.get("kind") == "PLANT" else ANIMALS[t["animal"]][5] if t.get("animal") else None
                if prod in PREMIUM:
                    cargo = max(1, t.get("yield_units", 0)) * self._px.get(prod, 0)
            stops.append(Stop(p, len(ops), need, val, key=p, gain=stop_gain(t, ops), due=due, cargo=cargo, w=w))
        return stops

    def fleet(self, farm, private, hour, extra):
        """Existing units (actual position/inventory, acting from this turn) + `extra` hires
        (spawning on shed tiles next turn, least-occupied first)."""
        pos = [tuple(farm["farmer"])] + [tuple(p) for p in farm.get("hands") or []]
        invs = private["inventories"]
        vs = [Vehicle(p, hour, dict(invs[u]) if u < len(invs) else {}, end=SHIFT_END,
                      cargo=sum(n * self._px.get(k, 0) for k, n in (invs[u] if u < len(invs) else {}).items() if k in PREMIUM) if HOLD or DROP_EVAL else 0.0)
              for u, p in enumerate(pos)]
        occ = {s_: 0 for s_ in SHED}
        for p in pos:
            if p in occ:
                occ[p] += 1
        for _ in range(extra):
            s_ = min(SHED, key=lambda q: (occ[q], SHED.index(q)))
            occ[s_] += 1
            vs.append(Vehicle(s_, hour + 1, {}, end=SHIFT_END))
        return vs

    def plan_routes(self, obs, farm, private, jobs):
        hour = obs["hour"]
        units = 1 + len(farm.get("hands") or [])
        can_hire = 0 if hour > 3 else MAX_UNITS - units
        self._px = obs["market"]["prices"]
        stops = self.stops_for(farm, jobs, hour)
        fleet = self.fleet(farm, private, hour, can_hire)
        budget = ROUTE_BUDGET if hour == 0 else ROUTE_BUDGET / 2
        if PACE_OVERAGE:   # actTimeout is 1 s; the game's 60 s overage bank is shared by the remaining hour 0-3 solves
            left = max(1, (LAST_DAY - obs["day"]) * 4 + 4 - min(hour, 3))
            share = max(0.0, obs.get("remainingOverageTime", 60) - OVERAGE_RESERVE) / left
            budget = min(budget, 0.8 + share * (2.0 if hour == 0 else 0.67))
        evals = ROUTE_EVALS
        if PACE_OVERAGE and EVAL_RATE:   # deterministic: the budget is spent as evaluations; wall clock is only a safety cap
            # the wall-clock cap only bites under CPU load; once the bank runs low it is the plan budget
            # itself (an exhausted bank kills the agent for the rest of the game: base died on day 27)
            ovt = obs.get("remainingOverageTime", 60)
            evals, budget = min(ROUTE_EVALS, int(budget * EVAL_RATE)), budget * (2.5 if ovt > SAFE_OVT else 1.0)
            if ovt < OVERAGE_RESERVE:
                budget = min(budget, 0.5)
        n, routes, dropped, ov = solve(stops, fleet, budget=budget, fixed=max(units, min(CHEAP_UNITS, len(fleet)) if hour <= 3 else units), hint=self.route_n if hour == 0 else units, evals=evals)
        self.log["dropped_last"] = (obs["day"], hour, len(dropped), n, ov)
        self.routes = {u: list(rt) for u, rt in enumerate(routes)}
        self.route_n = max(units, n)
        self.route_key = (obs["day"], hour, units)
        rn = self.log.setdefault("route_n", [0] * 30)
        rn[obs["day"]] = max(rn[obs["day"]], n)

    def assign_new(self, farm, private, jobs, hour):
        """Insert jobs that appeared after planning into the cheapest route."""
        known = {p for rt in self.routes.values() for p in rt}
        new = [p for p in jobs if p not in known]
        if not new:
            return
        keyed = self.stops_for(farm, jobs, hour)
        index = {st.key: i for i, st in enumerate(keyed)}
        fleet = self.fleet(farm, private, hour, 0)
        for p in new:
            best = None
            for u, rt in self.routes.items():
                if u >= len(fleet):
                    continue
                ids = [index[k] for k in rt if k in index]
                base = route_cost(fleet[u], keyed, ids)
                for q in range(len(ids) + 1):
                    c = route_cost(fleet[u], keyed, ids[:q] + [index[p]] + ids[q:]) - base
                    if best is None or c < best[0]:
                        best = (c, u, q)
            if best:
                _, u, q = best
                rt = [k for k in self.routes[u] if k in index]
                rt.insert(q, p)
                self.routes[u] = rt

    def strike_plan(self, farm, jobs, positions, invs, hour):
        """Melon strike: ripe melon tiles are split among units nearest-first (chains of up to STRIKE
        tiles); each unit harvests its tiles and walks the melons straight to the shed (DROP, sold
        the same turn). Returns {unit: action} for the units still on the strike."""
        tiles = {p for p, ops in jobs.items() if "HARVEST" in ops and isinstance(farm["tiles"][p[1]][p[0]], dict)
                 and farm["tiles"][p[1]][p[0]].get("crop") == "MELON"}
        if hour == 0:
            self.strike_tiles_n = len(tiles)
        self.strike_tiles = tiles
        for u in list(self.strike):
            self.strike[u] = [p for p in self.strike[u] if p in tiles]
        left = sorted(tiles - {p for L in self.strike.values() for p in L}, key=lambda p: (shed_dist(p), p))
        free = [u for u in range(len(positions)) if u not in self.strike
                and (invs[u] if u < len(invs) else {}).get("MELON", 0) == 0]
        while left and free:
            p = left[0]
            u = min(free, key=lambda u: (dist(positions[u], p), u))
            free.remove(u)
            chain = [p]; left.remove(p)
            while len(chain) < STRIKE and left:
                q = min(left, key=lambda q: (dist(chain[-1], q) + shed_dist(q), q))
                if dist(chain[-1], q) > STRIKE_CHAIN:
                    break
                chain.append(q); left.remove(q)
            self.strike[u] = chain
        out = {}
        for u, L in list(self.strike.items()):
            if u >= len(positions):
                continue
            pos = positions[u]
            inv = invs[u] if u < len(invs) else {}
            if L:
                out[u] = [step_toward(pos, L[0])] if pos != L[0] else ["HARVEST"]
            elif inv.get("MELON", 0) > 0:
                out[u] = ["DROP"] if pos in SHED else [step_toward(pos, min(SHED, key=lambda s_: dist(pos, s_)))]
            else:
                del self.strike[u]                 # delivered: back to the routes
        return out

    def route_action(self, u, pos, inv, jobs, shed, seeds, planting, farm, again=True):
        """Follow route u: load inputs at the shed, then work stops in order (deadly stops first
        late in the day); an empty route steals work from the most loaded route."""
        rt = [p for p in self.routes.get(u, []) if p in jobs]
        if self.hour >= min(15, FEED_HOUR):
            # deadly stops first, then (from FEED_HOUR) unfed animals: an unfed production night loses the care bank
            rt.sort(key=lambda p: -urgency(farm["tiles"][p[1]][p[0]], jobs[p], self.hour) // (1 if self.hour >= FEED_HOUR else 2))
        self.routes[u] = rt
        left = {c: seeds.get(c, 0) - planting.get(c, 0) for c in CROPS}
        seq = [Stop(p, 0, stop_need(jobs[p]), gain=stop_gain(farm["tiles"][p[1]][p[0]], jobs[p])) for p in rt]
        missing = [(k, n) for k, n in shortfall(inv, seq).items() if shed.get(k, 0) > 0]
        if missing and SHED_LAST and pos not in SHED and all(k != "WHEAT" for k, _ in missing):
            miss = {k for k, _ in missing}
            for p in rt:
                if any(k in miss and inv.get(k, 0) < n for k, n in stop_need(jobs[p]).items()):
                    continue
                op = next_op(jobs[p], farm["tiles"][p[1]][p[0]], inv, left)
                if op is None:
                    continue
                self._why, self._target = "before_shed", p
                if pos != p:
                    return [step_toward(pos, p)]
                if op.startswith("PLANT:"):
                    planting[op[6:]] = planting.get(op[6:], 0) + 1
                    return ["PLANT", op[6:]]
                if op.startswith("PLACE:"):
                    return ["PLACE", op[6:]]
                return [op]
        if missing:
            if pos in SHED:
                k, n = missing[0]
                n = min(n + PICK_MARGIN.get(k, 0), shed[k])
                self._why = "pickup"
                shed[k] -= n
                return ["PICKUP", k, n]
            self._why = "to_shed"
            return [step_toward(pos, near_shed(pos))]
        skipped = 0
        for p in rt:
            t = farm["tiles"][p[1]][p[0]]
            op = next_op(jobs[p], t, inv, left)
            if op is None:
                skipped += 1
                continue                      # not doable (yet): skip to the next stop
            self._why = ("to_stop" if again else "to_stolen") + ("_skip" if skipped else "")
            self._target = p
            if pos != p:
                return [step_toward(pos, p)]
            if op.startswith("PLANT:"):
                planting[op[6:]] = planting.get(op[6:], 0) + 1
                return ["PLANT", op[6:]]
            if op.startswith("PLACE:"):
                return ["PLACE", op[6:]]
            return [op]
        if again and self.steal(u, pos, jobs, farm, inv, left) is STOLE:
            return self.route_action(u, pos, inv, jobs, shed, seeds, planting, farm, again=False)
        return None

    def steal(self, u, pos, jobs, farm, inv, left):
        """Route finished: take the stop nearest to us from the most loaded other route."""
        best = None
        for v, rt in self.routes.items():
            if v == u or len(rt) <= 1:
                continue
            load = sum(len(jobs[p]) + 1 for p in rt if p in jobs)
            for p in rt[1:]:                  # never the stop its owner is heading to
                if p not in jobs or next_op(jobs[p], farm["tiles"][p[1]][p[0]], inv, left) is None:
                    continue
                if any(inv.get(k, 0) < n for k, n in stop_need(jobs[p]).items()):
                    continue                  # we could not finish it (e.g. FEED without wheat)
                key = (dist(pos, p) - 0.5 * load, p)
                if best is None or key < best[0]:
                    best = (key, v, p)
        if best is None:
            return None
        _, v, p = best
        self.routes[v].remove(p)
        self.routes[u] = [p]
        return STOLE

    def act(self, obs):
        me = obs["player"]
        farm = obs["farms"][me]
        private = obs["private"]
        day, hour = obs["day"], obs["hour"]
        if day != self.day:
            self.new_day(obs)
        self.hour = hour
        if hour == 0 and day in CHOOSE_DAYS and self.chosen_day != day:
            self.chosen_day = day
            self.choose_plan(obs)
        if hour == 0 and REACTOR and self.reacted_day != day:
            self.reacted_day = day
            self.react(obs)
        self.reserve(obs, farm)
        jobs = self.jobs(obs, farm, private)
        positions = [tuple(farm["farmer"])] + [tuple(p) for p in farm.get("hands") or []]
        invs = private["inventories"]
        shed = dict(private["shed"])
        seeds = dict(private["seeds"])
        planting = {}
        actions = []
        taken = {}
        # a unit keeps its claim while the tile still has work
        for u, p in list(self.claims.items()):
            if u >= len(positions) or p not in jobs:
                del self.claims[u]
            else:
                taken[p] = u
        self.zones(jobs, len(positions), day) if hour <= 1 or self.zone_key[1] != len(positions) else None
        # end-of-day overflow: the drop at midnight discards whatever exceeds the shed cap
        # units chosen to unload keep that job until their cargo is in (sold the same turn)
        carried = [sum(v for k, v in (invs[u] if u < len(invs) else {}).items() if k in PRODUCTS)
                   for u in range(len(positions))]
        if hour == 0:
            self.dropping = set()
        self.dropping = {u for u in self.dropping if u < len(positions) and carried[u] > 0}
        if hour >= DROP_FROM:
            excess = sum(carried) + sum(v for k, v in private["shed"].items() if k in PRODUCTS) - DROP_CAP                 - sum(carried[u] for u in self.dropping)
            for u in sorted(range(len(positions)), key=lambda u: (-carried[u], shed_dist(positions[u]))):
                if excess <= 0 or carried[u] < 5:
                    break
                if u not in self.dropping and shed_dist(positions[u]) <= 23 - hour:
                    self.dropping.add(u); excess -= carried[u]
            if day >= LAST_DAY and hour >= 16:
                self.dropping |= {u for u in range(len(positions)) if carried[u] > 0}
        self.droppers = set(self.dropping)
        if COURIER:
            px = obs["market"]["prices"]
            self.couriers = set()
            for u in range(len(positions)):
                inv = invs[u] if u < len(invs) else {}
                val = sum(n * px.get(k, 0) for k, n in inv.items() if k in PREMIUM)
                if MELON_COURIER and inv.get("MELON", 0) > 0 and hour <= 21 and positions[u] not in SHED and not any(
                        "HARVEST" in jobs.get(q, ()) and isinstance(farm["tiles"][q[1]][q[0]], dict)
                        and farm["tiles"][q[1]][q[0]].get("crop") == "MELON" for q in (self.routes.get(u) or [])):
                    self.couriers.add(u)          # melon race: sold before the rival's crew reaches the shed
                    continue
                thr = OPEN_COURIER if OPEN_COURIER and day < OPEN_UNTIL else COURIER
                if val >= thr and hour <= 21 and shed_dist(positions[u]) <= 23 - hour:
                    if COURIER_FINISH and not (COURIER_CAP and val >= COURIER_CAP) and any(
                            "HARVEST" in jobs.get(q, ()) and isinstance(farm["tiles"][q[1]][q[0]], dict)
                            and (farm["tiles"][q[1]][q[0]].get("crop") in PREMIUM or farm["tiles"][q[1]][q[0]].get("animal"))
                            for q in (self.routes.get(u) or [])[:3]):
                        continue                  # harvest the premium tiles queued next first, carry them together
                    self.couriers.add(u)
                elif COURIER_DONE and val >= COURIER_DONE and hour <= 21 and positions[u] not in SHED and not any(
                        "HARVEST" in jobs.get(q, ()) and isinstance(farm["tiles"][q[1]][q[0]], dict)
                        and (farm["tiles"][q[1]][q[0]].get("crop") in PREMIUM or farm["tiles"][q[1]][q[0]].get("animal"))
                        for q in (self.routes.get(u) or [])):
                    self.couriers.add(u)          # last premium harvest done: deliver now, not at midnight
                elif PASS_DROP and val >= PASS_DROP[1] and positions[u] not in SHED and hour <= 22:
                    nxt = (self.routes.get(u) or [None])[0]   # the shed is (almost) on the way to the next stop
                    if nxt is not None:
                        pos_ = positions[u]
                        s_ = min(SHED, key=lambda q: dist(pos_, q) + dist(q, nxt))
                        if dist(pos_, s_) + 1 + dist(s_, nxt) - dist(pos_, nxt) <= PASS_DROP[0]:
                            self.couriers.add(u)
        if self.buy_key != (day, hour):
            self.buy_key = (day, hour)
            est = farm["money"] + sum(max(0, private["shed"].get(it, 0)) * obs["market"]["prices"].get(it, 0) * 0.8
                                      for it in PRODUCTS if it not in ("WHEAT", "FERTILIZER"))
            self.buy_plan = self.morning_buys(obs, farm, private, jobs, est)
        avail = dict(private["seeds"])
        for o in self.buy_plan:
            if o[0] == "BUY_SEED":
                avail[o[1]] = avail.get(o[1], 0) + o[2]
        jobs = self.prune_plants(jobs, farm, avail)
        strike_act = self.strike_plan(farm, jobs, positions, invs, hour) if STRIKE and hour <= STRIKE_UNTIL else {}
        if strike_act or self.strike_on:
            jobs = {p: ops for p, ops in jobs.items() if p not in self.strike_tiles}
        if self.strike_on and not strike_act:
            self.strike_on = False
            self.route_key = (-1, -1, 0)           # strike over: re-plan routes from the units' real positions
        elif strike_act:
            self.strike_on = True
        if ROUTING:
            units = len(positions)
            if (hour <= 2 or self.route_key[0] != day or self.route_key[2] != units) \
                    and self.route_key[:2] != (day, hour):
                self.plan_routes(obs, farm, private, jobs)
            else:
                self.assign_new(farm, private, jobs, hour)
            for u in range(units):
                for p in self.routes.get(u, []):
                    taken[p] = u
        guard = self.guard(farm, jobs, positions, invs, shed, hour) if hour >= GUARD_FROM else {}
        for u, pos in enumerate(positions):
            inv = invs[u] if u < len(invs) else {}
            act = None
            if u in strike_act:
                act = strike_act[u]
                self._why, self._target = "strike", None
                actions.append(act)
                self._log_act(u, act, day)
                continue
            if u in guard:
                act = self.guard_action(u, pos, inv, guard[u], jobs, shed, farm)
                if act is not None:
                    self._why, self._target = "guard", guard[u]
                    actions.append(act)
                    self._log_act(u, act, day)
                    continue
            if COURIER and u in self.couriers and pos not in SHED and act is None:
                act = [step_toward(pos, min(SHED, key=lambda s_: dist(pos, s_)))]
                self._why = "courier"
                actions.append(act)
                self._log_act(u, act, day)
                continue
            if day < EAGER_UNTIL and pos in SHED:
                act = self.cash_drop(inv, obs["market"]["prices"], self.route_need(u, jobs))
            self._why, self._target = "other", None
            if act is not None:
                self._why = "cashdrop"
            if act is None and ROUTING and u not in self.droppers:
                act = self.route_action(u, pos, inv, jobs, shed, seeds, planting, farm)
            if act is None:
                self._why = "dropper" if u in self.droppers else "greedy"
                act = self.unit_action(u, pos, inv, jobs, taken, shed, seeds, planting, day, hour, farm)
            if IDLE_DROP and act and act[0] == "PASS":
                keep = self.route_need(u, jobs)
                sell = {k: n - keep.get(k, 0) for k, n in inv.items() if k in PRODUCTS and n - keep.get(k, 0) > 0}
                if sell and pos in SHED:
                    k = max(sell, key=lambda k: sell[k] * obs["market"]["prices"].get(k, 0))
                    act = ["PLACE", k, sell[k]]; self._why = "idledrop"
                elif sell:
                    act = [step_toward(pos, min(SHED, key=lambda s_: dist(pos, s_)))]; self._why = "idledrop"
            actions.append(act)
            self._log_act(u, act, day)
        if hour == 23:
            self.log_unfed(farm, jobs, positions, invs, day)
        market = self.market(obs, farm, private, jobs, actions)
        return {"farmer": actions[0], "hands": actions[1:], "market": market}

    # ---- runtime guard: nothing dies tonight that a unit could still save ----------
    def guard(self, farm, jobs, positions, invs, shed, hour):
        """{unit: tile}. Stops that are lost tonight if skipped (an animal unfed yesterday and not fed
        today, a plant dry yesterday and not watered today) and, from GUARD_FEED_ALL, every unfed
        animal (a missed night wipes its care bonus), each given to the unit that reaches it first
        (via the shed for wheat when it carries none) if it can still arrive in time."""
        crit = []
        for p, ops in jobs.items():
            t = farm["tiles"][p[1]][p[0]]
            if not isinstance(t, dict):
                continue
            if t.get("animal") and "FEED" in ops:
                if t.get("consecutive_unfed", 0) >= 1:
                    crit.append((0, p, True))
                elif hour >= GUARD_FEED_ALL:
                    crit.append((2, p, True))
            elif t.get("kind") == "PLANT" and "WATER" in ops and t.get("consecutive_unwatered", 0) >= 1:
                crit.append((1, p, False))
        if not crit:
            return {}
        left = 24 - hour                         # turns left today, including this one
        wheat = {u: (invs[u] if u < len(invs) else {}).get("WHEAT", 0) for u in range(len(positions))}
        free = set(range(len(positions)))
        out = {}
        for _, p, feed in sorted(crit):
            best = None
            for u in free:
                pos = positions[u]
                if feed and wheat[u] <= 0:
                    if shed.get("WHEAT", 0) <= 0:
                        continue
                    s_ = near_shed(pos)
                    eta = dist(pos, s_) + 1 + dist(s_, p)
                else:
                    eta = dist(pos, p)
                if eta + 1 <= left and (best is None or eta < best[0]):
                    best = (eta, u)
            if best:
                out[best[1]] = p
                free.discard(best[1])
                if feed:
                    wheat[best[1]] -= 1
        return out

    def guard_action(self, u, pos, inv, p, jobs, shed, farm):
        ops = jobs.get(p)
        if not ops:
            return None
        if "FEED" in ops and inv.get("WHEAT", 0) <= 0:
            if pos in SHED and shed.get("WHEAT", 0) > 0:
                n = min(shed["WHEAT"], 3)
                shed["WHEAT"] -= n
                return ["PICKUP", "WHEAT", n]
            return [step_toward(pos, near_shed(pos))]
        if pos != p:
            return [step_toward(pos, p)]
        op = next_op(ops, farm["tiles"][p[1]][p[0]], inv, {})
        if op is None or op.startswith("PLANT:") or op.startswith("PLACE:"):
            return None
        return [op]

    def _log_act(self, u, act, day):
            op = act[0]
            W = self.log.setdefault("why", [dict() for _ in range(30)])[day]
            key = ("M:" if op in MOVES else "O:") + self._why
            W[key] = W.get(key, 0) + 1
            if op in MOVES:
                last = self._last_move.get(u)
                if last and MOVES[last][0] == -MOVES[op][0] and MOVES[last][1] == -MOVES[op][1]:
                    W["reversal"] = W.get("reversal", 0) + 1
                if self._target is not None and self._last_target.get(u) not in (None, self._target)                         and self._last_move.get(u):
                    W["retarget"] = W.get("retarget", 0) + 1
                self._last_move[u] = op
                self._last_target[u] = self._target
            else:
                self._last_move[u] = None
                self._last_target[u] = None
            if op in MOVES:
                self.log["moves"][day] += 1
            elif op == "PASS":
                self.log["idle"][day] += 1
            else:
                self.log["ops"][day] += 1
                self.log["by_op"][day][op] = self.log["by_op"][day].get(op, 0) + 1

    def log_unfed(self, farm, jobs, positions, invs, day):
        """Diagnostics: for each animal still unfed at hour 23, where its FEED stop was."""
        L = self.log.setdefault("unfed", [[] for _ in range(30)])
        owner = {p: (u, i) for u, rt in self.routes.items() for i, p in enumerate(rt)}
        for y in range(BOARD):
            for x in range(BOARD):
                t = farm["tiles"][y][x]
                if isinstance(t, dict) and t.get("animal") and not t.get("fed_today"):
                    p = (x, y)
                    u, i = owner.get(p, (None, None))
                    if p not in jobs:
                        why = "no_job"
                    elif u is None:
                        why = "unrouted"
                    else:
                        inv = invs[u] if u < len(invs) else {}
                        why = f"route{u}@{i}/{len(self.routes[u])} wheat={inv.get('WHEAT', 0)} dist={dist(positions[u], p) if u < len(positions) else -1}"
                    L[day].append((p, t["animal"][:2], t.get("consecutive_unfed", 0), why))

    def route_need(self, u, jobs):
        """Inputs (wheat, fertilizer, animals) the rest of unit u's route uses."""
        need = {}
        for p in self.routes.get(u, []):
            for op in jobs.get(p, []):
                k = "WHEAT" if op == "FEED" else "FERTILIZER" if op == "FERTILIZE" else op[6:] if op.startswith("PLACE:") else None
                if k:
                    need[k] = need.get(k, 0) + 1
        return need

    @staticmethod
    def cash_drop(inv, px, keep):
        """Early game: a unit at the shed puts sellable goods in at once, so they sell this hour
        instead of after the end-of-day drop (one turn per item type, worth at least $60)."""
        best = None
        for k, n in inv.items():
            n -= keep.get(k, 0)
            if k in PRODUCTS and k not in ("WHEAT", "FERTILIZER") or k == "FERTILIZER" and not keep.get(k):
                pass
            else:
                continue
            if n > 0 and n * px.get(k, 0) >= 60:
                if best is None or n * px[k] > best[0]:
                    best = (n * px[k], k, n)
        return ["PLACE", best[1], best[2]] if best else None

    def unit_action(self, u, pos, inv, jobs, taken, shed, seeds, planting, day, hour, farm):
        cargo = sum(v for k, v in inv.items() if k in PRODUCTS)
        if u in self.droppers and cargo > 0:
            if pos in SHED:
                return ["DROP"]
            return [step_toward(pos, min(SHED, key=lambda s_: dist(pos, s_)))]
        # loading at the shed: wheat for feeding, fertilizer, animals to place
        if pos in SHED:
            need_feed = sum(1 for p, ops in jobs.items() if "FEED" in ops and taken.get(p, u) == u)
            feed_share = min(need_feed, 8)
            if inv.get("WHEAT", 0) < feed_share and shed.get("WHEAT", 0) > 0 and self.claims.get(u) is None:
                n = min(shed["WHEAT"], feed_share - inv.get("WHEAT", 0) + 2)
                shed["WHEAT"] -= n
                return ["PICKUP", "WHEAT", n]
            for p, ops in jobs.items():
                for op in ops:
                    if op.startswith("PLACE:") and taken.get(p, u) == u:
                        kind = op[6:]
                        if inv.get(kind, 0) < 1 and shed.get(kind, 0) > 0:
                            shed[kind] -= 1
                            return ["PICKUP", kind, 1]
            need_fert = sum(1 for p, ops in jobs.items() if "FERTILIZE" in ops and taken.get(p, u) == u)
            if need_fert and inv.get("FERTILIZER", 0) < min(need_fert, 5) and shed.get("FERTILIZER", 0) > 0 \
                    and self.claims.get(u) is None:
                n = min(shed["FERTILIZER"], 5)
                shed["FERTILIZER"] -= n
                return ["PICKUP", "FERTILIZER", n]
        target = self.claims.get(u)
        if target is None:
            left = {c: seeds.get(c, 0) - planting.get(c, 0) for c in CROPS}
            target = self.choose(u, pos, inv, jobs, taken, left, farm)
            if target is None:
                if any(inv.values()) and pos in SHED and (day >= LAST_DAY or hour >= 20):
                    return ["DROP"]
                if day >= LAST_DAY and any(inv.values()):
                    return [step_toward(pos, min(SHED, key=lambda s: dist(pos, s)))]
                return ["PASS"]
            self.claims[u] = target
            taken[target] = u
        if pos != target:
            return [step_toward(pos, target)]
        t = farm["tiles"][target[1]][target[0]]
        left = {c: seeds.get(c, 0) - planting.get(c, 0) for c in CROPS}
        op = next_op(jobs[target], t, inv, left)
        if op is not None:
            if op.startswith("PLANT:"):
                planting[op[6:]] = planting.get(op[6:], 0) + 1
                return ["PLANT", op[6:]]
            if op.startswith("PLACE:"):
                return ["PLACE", op[6:]]
            return [op]
        # nothing doable here right now (missing input): release the tile
        del self.claims[u]
        taken.pop(target, None)
        return ["PASS"]

    def zones(self, jobs, n_units, day):
        """Serpentine sweep: every quadrant is walked row by row outward from its shed corner; the
        sequence of job tiles is cut into n_units contiguous segments of balanced work."""
        key = (day, n_units)
        if self.zone_key == key:
            return
        self.zone_key = key
        order = [p for p in SWEEP if p in jobs]
        w = [len(jobs[p]) + 1.0 for p in order]
        total = sum(w) or 1.0
        self.segment = {u: [] for u in range(n_units)}
        acc = 0.0
        for p, wi in zip(order, w):
            z = min(n_units - 1, int(acc / total * n_units))
            self.segment[z].append(p)
            acc += wi

    def choose(self, u, pos, inv, jobs, taken, seeds_left, farm):
        # urgent tiles anywhere first, then the unit's own sweep segment in order, then help others
        urgent = [p for p, ops in jobs.items() if p not in taken
                  and urgency(farm["tiles"][p[1]][p[0]], ops, self.hour) >= 2
                  and next_op(ops, farm["tiles"][p[1]][p[0]], inv, seeds_left) is not None]
        if urgent:
            return min(urgent, key=lambda p: dist(pos, p))
        mine = [p for p in (self.segment.get(u, []) if SWEEP_ROUTING else []) if p in jobs and p not in taken
                and next_op(jobs[p], farm["tiles"][p[1]][p[0]], inv, seeds_left) is not None]
        if mine:
            return min(mine, key=lambda p: (dist(pos, p), SWEEP.index(p)))
        best, bd = None, 1e9
        for p, ops in jobs.items():
            if p in taken:
                continue
            if next_op(ops, farm["tiles"][p[1]][p[0]], inv, seeds_left) is None:
                continue
            d = dist(pos, p) - 0.1 * len(ops) - URGENT * urgency(farm["tiles"][p[1]][p[0]], ops, self.hour)
            z = self.zone_of.get(p)
            if z is not None and z != u:
                d += ZONE_PENALTY          # other units' sectors only when ours is done
            if d < bd:
                best, bd = p, d
        return best


_FARMS = {}
PUMP = os.environ.get("SUB52_PUMP", "0") == "1"   # sub 58's wheat pump as a market layer (pump.py; sub 58 nets ~$7k more on wheat than we do)


def agent(obs, config=None):
    me = obs["player"]
    f = _FARMS.get(me)
    if f is None or obs["step"] == 0:
        import copy
        f = _FARMS[me] = Farm(copy.deepcopy(PLAN))
        if obs["day"] > 0:
            f.takeover(obs)
    try:
        act = f.act(obs)
        if PUMP:
            try:
                import pump
                act = pump.layer(obs, act)
            except Exception:
                import traceback
                f.log.setdefault("errors", []).append(traceback.format_exc()[-400:])
        return act
    except Exception:
        import traceback
        f.log.setdefault("errors", []).append(traceback.format_exc()[-400:])
        return {"farmer": ["PASS"], "hands": [["PASS"] for _ in obs["farms"][me].get("hands") or []], "market": []}
