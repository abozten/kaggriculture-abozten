"""Melon strike layer (sub 52 PLAN.md §16) wrapped around a tape agent (sub 58 lineage).

Melons cannot be harvested before age 10 and only the town center drains them (1 a day), so on the
ripe day the first ~70 melons sold fetch ~$240 and the next ~70 ~$150. Sub 58's crews deliver theirs
at hours 9-11. From hour 0 of the ripe day this layer sends the nearest units straight to the ripe
melons (up to CHAIN tiles each), back to the shed, PLACEs the melons and sells them the same turn.
All other units and turns keep the base agent's actions.
"""
import os

SHED = ((4, 4), (5, 4), (4, 5), (5, 5))
CHAIN = int(os.environ.get("MSTRIKE_CHAIN", 1))
UNTIL = int(os.environ.get("MSTRIKE_UNTIL", 14))
MAX_UNITS = int(os.environ.get("MSTRIKE_UNITS", 99))   # at most this many units on the strike


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def step_toward(pos, target):
    x, y = pos
    tx, ty = target
    if x != tx:
        return "EAST" if tx > x else "WEST"
    if y != ty:
        return "SOUTH" if ty > y else "NORTH"
    return "PASS"


class Strike:
    def __init__(self):
        self.day = -1
        self.jobs = {}          # unit -> [tiles]
        self.done = set()       # units that finished their strike today

    def act(self, obs, base_action):
        day, hour = obs["day"], obs["hour"]
        if day != self.day:
            self.day, self.jobs, self.done = day, {}, set()
        if hour > UNTIL:
            return base_action
        me = obs["player"]
        farm = obs["farms"][me]
        tiles = {(x, y) for y, row in enumerate(farm["tiles"]) for x, t in enumerate(row)
                 if isinstance(t, dict) and t.get("crop") == "MELON" and day - t["planted_day"] >= 10}
        positions = [tuple(farm["farmer"])] + [tuple(p) for p in farm.get("hands") or []]
        invs = obs["private"]["inventories"]
        if not tiles and not self.jobs:
            return base_action
        for u in list(self.jobs):
            self.jobs[u] = [p for p in self.jobs[u] if p in tiles]
        left = sorted(tiles - {p for L in self.jobs.values() for p in L},
                      key=lambda p: (min(dist(p, s) for s in SHED), p))
        free = [u for u in range(len(positions)) if u not in self.jobs and u not in self.done]
        while left and free and len(self.jobs) < MAX_UNITS:
            p = left[0]
            u = min(free, key=lambda u: (dist(positions[u], p), u))
            free.remove(u)
            chain = [left.pop(0)]
            while len(chain) < CHAIN and left:
                q = min(left, key=lambda q: dist(chain[-1], q))
                if dist(chain[-1], q) > 2:
                    break
                chain.append(q); left.remove(q)
            self.jobs[u] = chain
        acts = [base_action.get("farmer") or ["PASS"]] + list(base_action.get("hands") or [])
        acts += [["PASS"]] * (len(positions) - len(acts))
        sell = 0
        for u, L in list(self.jobs.items()):
            if u >= len(positions):
                continue
            pos = positions[u]
            inv = invs[u] if u < len(invs) else {}
            if L:
                acts[u] = [step_toward(pos, L[0])] if pos != L[0] else ["HARVEST"]
            elif inv.get("MELON", 0) > 0:
                if pos in SHED:
                    acts[u] = ["PLACE", "MELON", inv["MELON"]]
                    sell += inv["MELON"]
                else:
                    acts[u] = [step_toward(pos, min(SHED, key=lambda s: dist(pos, s)))]
            else:
                del self.jobs[u]
                self.done.add(u)
        market = [m for m in (base_action.get("market") or []) if not (m and m[0] == "SELL" and m[1] == "MELON")]
        held = obs["private"]["shed"].get("MELON", 0) + sell
        if held > 0:
            market = [["SELL", "MELON", held]] + market
        return {"farmer": acts[0], "hands": acts[1:], "market": market[:10]}


def wrap(base):
    strikes = {}

    def agent(obs, config=None):
        a = base(obs, config)
        me = obs["player"]
        if obs["step"] == 0 or me not in strikes:
            strikes[me] = Strike()
        try:
            return strikes[me].act(obs, a)
        except Exception:
            return a
    return agent
