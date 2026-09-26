"""Daily vehicle routing for the farm (capacitated VRP with shifts, pickups and service times).

Vehicles are units (farmer + hands): start tile, first acting turn, inventory; a shift ends after
turn 23. Stops are tiles with a list of ops (service time = number of ops) and input needs (wheat
for FEED, fertilizer for FERTILIZE, animals for PLACE). A route whose needs exceed what the unit
carries starts with a detour to the nearest shed-access tile and one PICKUP turn per input type.
Travel is Manhattan distance (units walk through locked land).

solve() picks the smallest fleet whose routes fit their shifts (hires cost Fibonacci), building
routes by regret insertion and improving them with 2-opt, or-opt, relocate and swap moves until no
move helps or the time budget runs out. Stops that do not fit even with the largest fleet are
dropped lowest-value first.
"""
import os
import time

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
DAY_END = 24          # a unit acts on turns t0 .. 23
BIG = 1000.0


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def near_shed(p):
    return min(SHED, key=lambda s: (dist(p, s), s))


class Stop:
    __slots__ = ("pos", "service", "need", "value", "key", "gain", "due", "cargo", "w")

    def __init__(self, pos, service, need=None, value=1.0, key=None, gain=None, due=None, cargo=0.0, w=1.0):
        self.w = w                      # lateness weight (a melon-race stop costs more per late turn)
        self.cargo = cargo              # $ of premium goods the stop puts in the unit's pockets (HOLD)
        self.due = due                  # soft deadline (turn); lateness costs LATE per turn
        self.pos = pos
        self.service = service
        self.need = need or {}
        self.gain = gain or {}          # inputs the stop yields to the unit (collected fertilizer, harvested wheat)
        self.value = value
        self.key = key if key is not None else pos


class Vehicle:
    __slots__ = ("pos", "t0", "inv", "end", "cargo")

    def __init__(self, pos, t0, inv=None, end=DAY_END, cargo=0.0):
        self.cargo = cargo
        self.pos = pos
        self.t0 = t0
        self.inv = inv or {}
        self.end = end


def shortfall(inv, seq):
    """Inputs to fetch from the shed before a route: the largest running deficit of each input
    along the stops in order (stops consume `need` first, then add their `gain`)."""
    bal = dict(inv)
    short = {}
    for st in seq:
        for k, n in st.need.items():
            b = bal.get(k, 0) - n
            bal[k] = b
            if b < 0 and -b > short.get(k, 0):
                short[k] = -b
        for k, n in st.gain.items():
            bal[k] = bal.get(k, 0) + n
    return short


LATE = float(os.environ.get("SUB52_LATE", 2.0))   # cost per turn a stop finishes past its due turn


DROP_V = float(os.environ.get("SUB52_COURIER", 800)) if os.environ.get("SUB52_DROP_EVAL", "0") == "1" else 0.0
DROP_CAP = float(os.environ.get("SUB52_COURIER_CAP", 0))
HOLD_ABS = float(os.environ.get("SUB52_HOLD_ABS", 0.0))   # turns of cost per $ x delivery turn (with DROP_EVAL)
_HELD = [0.0]


def route_eval(v, stops, route):
    """(turn the route finishes incl. the pickup detour, total lateness past the stops' due turns).
    With DROP_EVAL the courier rule is part of the route: after a stop, cargo worth DROP_V goes to the
    shed (unless the next stop is another premium harvest and the cargo is under DROP_CAP)."""
    t = v.t0
    pos = v.pos
    types = len(shortfall(v.inv, [stops[i] for i in route]))
    if types:
        s = near_shed(pos)
        t += dist(pos, s) + types
        pos = s
    late = 0
    if DROP_V:
        cargo = v.cargo
        held = 0.0
        n = len(route)
        for k, i in enumerate(route):
            st = stops[i]
            t += dist(pos, st.pos) + st.service
            pos = st.pos
            if st.due is not None and t > st.due:
                late += (t - st.due) * st.w
            if st.cargo:
                cargo += st.cargo
            if cargo >= DROP_V and not (k + 1 < n and stops[route[k + 1]].cargo and cargo < DROP_CAP):
                s = near_shed(pos)
                t += dist(pos, s) + 1
                pos = s
                held += cargo * t
                cargo = 0.0
        if cargo:
            held += cargo * max(t, DAY_END)
        _HELD[0] = held
        return t, late
    for i in route:
        st = stops[i]
        t += dist(pos, st.pos) + st.service
        pos = st.pos
        if st.due is not None and t > st.due:
            late += (t - st.due) * st.w
    return t, late


def route_time(v, stops, route):
    """Turn at which the route finishes (including the pickup detour); compare to v.end."""
    return route_eval(v, stops, route)[0]


EVALS = [0]


HOLD = float(os.environ.get("SUB52_HOLD", 0.0))   # turns of cost per $-turn premium cargo rides in pockets before the shed


def hold_cost(v, stops, route):
    """$-turns of premium cargo held: each harvest's cargo rides from its stop until the unit walks
    back to the shed after its last stop (goods still held at midnight are sold next morning)."""
    t = v.t0
    pos = v.pos
    types = len(shortfall(v.inv, [stops[i] for i in route]))
    if types:
        s = near_shed(pos)
        t += dist(pos, s) + types
        pos = s
    held = [(v.cargo, t)] if v.cargo else []
    for i in route:
        st = stops[i]
        t += dist(pos, st.pos) + st.service
        pos = st.pos
        if st.cargo:
            held.append((st.cargo, t))
    if not held:
        return 0.0
    drop = min(t + dist(pos, near_shed(pos)) + 1, DAY_END)
    return sum(c * (drop - t_i) for c, t_i in held)


def cost(v, stops, route):
    EVALS[0] += 1
    t, late = route_eval(v, stops, route)
    c = BIG * max(0, t - v.end) + (t - v.t0) + LATE * late
    if HOLD:
        c += HOLD * hold_cost(v, stops, route)
    if DROP_V and HOLD_ABS:
        c += HOLD_ABS * _HELD[0]
    return c


class Solver:
    def __init__(self, stops, vehicles, deadline, max_evals):
        self.stops = stops
        self.veh = vehicles
        self.deadline = deadline
        self.max_evals = max_evals

    def out_of_time(self):
        return EVALS[0] > self.max_evals or time.perf_counter() > self.deadline

    # ---- construction: regret-2 insertion --------------------------------------------
    def best_insert(self, r, i, routes, costs):
        rt = routes[r]
        bc, bp = None, None
        for p in range(len(rt) + 1):
            c = cost(self.veh[r], self.stops, rt[:p] + [i] + rt[p:]) - costs[r]
            if bc is None or c < bc:
                bc, bp = c, p
        return bc, bp

    def construct(self, n, order=None):
        """Regret-2 insertion. The best insertion of every open stop into every route is cached;
        after an insertion only the changed route's column is recomputed (O(stops x route length)
        per step instead of O(stops x routes x route length))."""
        routes = [[] for _ in range(n)]
        costs = [cost(self.veh[r], self.stops, []) for r in range(n)]
        todo = list(order if order is not None else range(len(self.stops)))
        ins = {i: [self.best_insert(r, i, routes, costs) for r in range(n)] for i in todo}
        while todo:
            best = None
            for i in todo:
                row = ins[i]
                b1 = b2 = None
                r1 = None
                for r in range(n):
                    c = row[r][0]
                    if b1 is None or c < b1:
                        b2, b1, r1 = b1, c, r
                    elif b2 is None or c < b2:
                        b2 = c
                regret = (b2 - b1) if b2 is not None else 0.0
                key = (regret, -b1)
                if best is None or key > best[0]:
                    best = (key, i, r1, row[r1][1])
            _, i, r, p = best
            routes[r].insert(p, i)
            costs[r] = cost(self.veh[r], self.stops, routes[r])
            todo.remove(i)
            del ins[i]
            if self.out_of_time():
                # finish cheaply: cached cheapest insertion for the rest
                for j in todo:
                    rr = min(range(n), key=lambda q: ins[j][q][0])
                    c, pp = self.best_insert(rr, j, routes, costs)
                    routes[rr].insert(pp, j)
                    costs[rr] = cost(self.veh[rr], self.stops, routes[rr])
                break
            for j in todo:
                ins[j][r] = self.best_insert(r, j, routes, costs)
        return routes

    # ---- local search -------------------------------------------------------------------
    def improve(self, routes):
        n = len(routes)
        costs = [cost(self.veh[r], self.stops, routes[r]) for r in range(n)]
        improved = True
        while improved and not self.out_of_time():
            improved = False
            # intra-route: 2-opt and or-opt (segments of 1..3)
            for r in range(n):
                rt = routes[r]
                L = len(rt)
                for a in range(L - 1):
                    for b in range(a + 1, L):
                        cand = rt[:a] + rt[a:b + 1][::-1] + rt[b + 1:]
                        c = cost(self.veh[r], self.stops, cand)
                        if c < costs[r] - 1e-9:
                            routes[r], costs[r], rt = cand, c, cand
                            improved = True
                for seg in (1, 2, 3):
                    for a in range(0, len(rt) - seg + 1):
                        piece = rt[a:a + seg]
                        rest = rt[:a] + rt[a + seg:]
                        for p in range(len(rest) + 1):
                            if p == a:
                                continue
                            cand = rest[:p] + piece + rest[p:]
                            c = cost(self.veh[r], self.stops, cand)
                            if c < costs[r] - 1e-9:
                                routes[r], costs[r], rt = cand, c, cand
                                improved = True
                                break
                if self.out_of_time():
                    return routes
            # inter-route: relocate
            for r1 in range(n):
                for a in range(len(routes[r1])):
                    if a >= len(routes[r1]):
                        break
                    i = routes[r1][a]
                    rest = routes[r1][:a] + routes[r1][a + 1:]
                    c_rest = cost(self.veh[r1], self.stops, rest)
                    gain0 = costs[r1] - c_rest
                    best = None
                    for r2 in range(n):
                        if r2 == r1:
                            continue
                        rt2 = routes[r2]
                        for p in range(len(rt2) + 1):
                            cand = rt2[:p] + [i] + rt2[p:]
                            delta = cost(self.veh[r2], self.stops, cand) - costs[r2]
                            if delta < gain0 - 1e-9 and (best is None or delta < best[0]):
                                best = (delta, r2, cand)
                    if best:
                        delta, r2, cand = best
                        routes[r1], costs[r1] = rest, c_rest
                        routes[r2], costs[r2] = cand, costs[r2] + delta
                        improved = True
                if self.out_of_time():
                    return routes
            # inter-route: swap single stops
            for r1 in range(n):
                for r2 in range(r1 + 1, n):
                    for a in range(len(routes[r1])):
                        for b in range(len(routes[r2])):
                            c1 = routes[r1][:a] + [routes[r2][b]] + routes[r1][a + 1:]
                            c2 = routes[r2][:b] + [routes[r1][a]] + routes[r2][b + 1:]
                            n1 = cost(self.veh[r1], self.stops, c1)
                            n2 = cost(self.veh[r2], self.stops, c2)
                            if n1 + n2 < costs[r1] + costs[r2] - 1e-9:
                                routes[r1], routes[r2], costs[r1], costs[r2] = c1, c2, n1, n2
                                improved = True
                                break
                if self.out_of_time():
                    return routes
        return routes

    def overflow(self, routes):
        return sum(max(0, route_time(self.veh[r], self.stops, routes[r]) - self.veh[r].end)
                   for r in range(len(routes)))


def lower_bound(stops, vehicles):
    work = sum(s.service + 1 for s in stops)
    cap, n = 0, 0
    for v in vehicles:
        if cap >= work:
            break
        cap += v.end - v.t0 - 3
        n += 1
    return max(1, n)


def solve(stops, vehicles, budget=0.4, fixed=None, evals=30000, hint=None):
    """vehicles: the fleet in hiring order (vehicles[0] = farmer). Returns (n_used, routes, dropped).
    `fixed`: number of vehicles that already exist (the fleet never shrinks below it)."""
    t_start = time.perf_counter()
    deadline = t_start + budget          # safety cap; each attempt is bounded by `evals`
    stops = list(stops)
    idx = list(range(len(stops)))
    dropped = []
    lo = max(fixed or 1, lower_bound(stops, vehicles))
    hi = len(vehicles)
    lo = min(lo, hi)
    tried = {}

    def attempt(n):
        """Fleet of n: construction + local search with its own evaluation budget."""
        if n not in tried:
            EVALS[0] = 0
            slv = Solver(stops, vehicles, deadline, evals)
            order = sorted(idx, key=lambda i: -stops[i].value)
            routes = slv.improve(slv.construct(n, order))
            tried[n] = (routes, slv.overflow(routes))
        return tried[n]

    # smallest feasible fleet: try the hint (yesterday's size), then binary search
    n = min(max(lo, hint or lo), hi)
    if attempt(n)[1] == 0:
        hi_ok = n
        lo_bad = lo - 1
    else:
        lo_bad = n
        hi_ok = None
        if attempt(hi)[1] == 0:
            hi_ok = hi
    if hi_ok is not None:
        while hi_ok - lo_bad > 1 and time.perf_counter() < deadline:
            mid = (hi_ok + lo_bad) // 2
            if attempt(mid)[1] == 0:
                hi_ok = mid
            else:
                lo_bad = mid
        n = hi_ok
        routes, ov = attempt(n)
    else:
        # even the full fleet overflows: drop the lowest-value stops until it fits
        n = hi
        routes, ov = attempt(n)
        while ov > 0 and idx and time.perf_counter() < deadline:
            j = min(idx, key=lambda i: (stops[i].value, -stops[i].service))
            dropped.append(stops[j].key)
            idx.remove(j)
            tried.pop(n, None)
            routes, ov = attempt(n)
    return n, [[stops[i].key for i in rt] for rt in routes], dropped, ov


if __name__ == "__main__":
    # benchmark: a day of the fidelity plan (~60 stops over NW+NE)
    import random
    rng = random.Random(1)
    tiles = [(x, y) for y in range(5) for x in range(10)]
    rng.shuffle(tiles)
    stops = []
    for p in tiles[:44]:
        stops.append(Stop(p, rng.choice([1, 1, 2, 2, 4]), value=1.0))
    for p in [(3, 4), (4, 3), (3, 3), (5, 3), (6, 4), (6, 3)]:
        stops.append(Stop(p, 3, {"WHEAT": 1}, value=3.0))
    fleet = [Vehicle((4, 4), 0)] + [Vehicle(s, 1) for s in [(5, 4), (4, 5), (5, 5), (4, 4)] * 4]
    t = time.perf_counter()
    n, routes, dropped, ov = solve(stops, fleet, budget=0.5)
    work = sum(s.service for s in stops)
    tt = sum(route_time(fleet[r], {s.key: s for s in stops} and stops, []) for r in range(0))
    print(f"stops={len(stops)} work={work} units={n} overflow={ov} dropped={len(dropped)} secs={time.perf_counter()-t:.2f}")
    keyed = {s.key: s for s in stops}
    moves = 0
    for r, rt in enumerate(routes):
        v = fleet[r]; pos = v.pos; m = 0
        for k in rt:
            m += dist(pos, keyed[k].pos); pos = keyed[k].pos
        moves += m
    print(f"moves={moves} moves/op={moves/work:.2f} ops/unit-turn={work/sum(24-fleet[r].t0 for r in range(n)):.2f}")
