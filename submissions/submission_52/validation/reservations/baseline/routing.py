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
import time

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
DAY_END = 24          # a unit acts on turns t0 .. 23
BIG = 1000.0


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def near_shed(p):
    return min(SHED, key=lambda s: (dist(p, s), s))


class Stop:
    __slots__ = ("pos", "service", "need", "value", "key")

    def __init__(self, pos, service, need=None, value=1.0, key=None):
        self.pos = pos
        self.service = service
        self.need = need or {}
        self.value = value
        self.key = key if key is not None else pos


class Vehicle:
    __slots__ = ("pos", "t0", "inv", "end")

    def __init__(self, pos, t0, inv=None, end=DAY_END):
        self.pos = pos
        self.t0 = t0
        self.inv = inv or {}
        self.end = end


def route_time(v, stops, route):
    """Turn at which the route finishes (including the pickup detour); compare to v.end."""
    need = {}
    for i in route:
        for k, n in stops[i].need.items():
            need[k] = need.get(k, 0) + n
    t = v.t0
    pos = v.pos
    types = sum(1 for k, n in need.items() if n > v.inv.get(k, 0))
    if types:
        s = near_shed(pos)
        t += dist(pos, s) + types
        pos = s
    for i in route:
        st = stops[i]
        t += dist(pos, st.pos) + st.service
        pos = st.pos
    return t


EVALS = [0]


def cost(v, stops, route):
    EVALS[0] += 1
    t = route_time(v, stops, route)
    return BIG * max(0, t - v.end) + (t - v.t0)


class Solver:
    def __init__(self, stops, vehicles, deadline, max_evals):
        self.stops = stops
        self.veh = vehicles
        self.deadline = deadline
        self.max_evals = max_evals

    def out_of_time(self):
        return EVALS[0] > self.max_evals or time.perf_counter() > self.deadline

    # ---- construction: regret-2 insertion --------------------------------------------
    def construct(self, n, order=None):
        routes = [[] for _ in range(n)]
        costs = [cost(self.veh[r], self.stops, []) for r in range(n)]
        todo = list(order if order is not None else range(len(self.stops)))
        while todo:
            best = None
            for i in todo:
                opts = []
                for r in range(n):
                    rt = routes[r]
                    bc, bp = None, None
                    for p in range(len(rt) + 1):
                        c = cost(self.veh[r], self.stops, rt[:p] + [i] + rt[p:]) - costs[r]
                        if bc is None or c < bc:
                            bc, bp = c, p
                    opts.append((bc, r, bp))
                opts.sort()
                regret = (opts[1][0] - opts[0][0]) if len(opts) > 1 else 0.0
                key = (regret, -opts[0][0])
                if best is None or key > best[0]:
                    best = (key, i, opts[0][1], opts[0][2])
            _, i, r, p = best
            routes[r].insert(p, i)
            costs[r] = cost(self.veh[r], self.stops, routes[r])
            todo.remove(i)
            if self.out_of_time():
                # finish cheaply: append the rest to the least loaded routes
                for i in todo:
                    r = min(range(n), key=lambda r: route_time(self.veh[r], self.stops, routes[r]))
                    routes[r].append(i)
                break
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


def solve(stops, vehicles, budget=0.4, fixed=None, evals=60000):
    """vehicles: the fleet in hiring order (vehicles[0] = farmer). Returns (n_used, routes, dropped).
    `fixed`: number of vehicles that already exist (the fleet never shrinks below it)."""
    t_start = time.perf_counter()
    deadline = t_start + budget          # safety cap; the search itself is bounded by `evals`
    EVALS[0] = 0
    stops = list(stops)
    idx = list(range(len(stops)))
    dropped = []
    n = max(fixed or 1, lower_bound(stops, vehicles))
    best = None
    while True:
        n = min(n, len(vehicles))
        slv = Solver(stops, vehicles, deadline, evals)
        order = sorted(idx, key=lambda i: -stops[i].value)
        routes = slv.construct(n, order)
        routes = slv.improve(routes)
        ov = slv.overflow(routes)
        best = (n, routes, ov)
        if ov == 0 or slv.out_of_time():
            break
        if n >= len(vehicles):
            # drop the lowest-value stop and retry with the full fleet
            if not idx:
                break
            j = min(idx, key=lambda i: (stops[i].value, -stops[i].service))
            dropped.append(stops[j].key)
            idx.remove(j)
            continue
        n += 1
    n, routes, ov = best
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
