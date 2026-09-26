
# --------------------------------------------------------------------------- sub 59: robust tape executor
# Appended after chassis.py. A route is a recorded tape plus its "ghost": the position of every unit
# at every step in the game the tape was recorded in. Each real unit tracks its ghost (walks to it when
# displaced, e.g. hired late or spawned on another shed tile), repairs no-op actions on its tile, and
# the market layer keeps the tape solvent: it simulates fills against our cash, sells planned stock
# ahead to cover a shortfall, and carries unfilled buys/hires forward.
import math as _math

_RTE_PX = {
    "WHEAT": (25, 400, "sqrt", 0.80, "log", 0.20), "CARROT": (35, 450, "hinge", 1.00, "sqrt", 0.70),
    "TOMATO": (60, 200, "hinge", 0.40, "sqrt", 0.60), "STRAWBERRY": (120, 100, "sqrt", 0.70, "linear", 1.60),
    "MELON": (250, 300, "log", 0.20, "sq", 3.60), "EGG": (50, 332, "hinge", 0.40, "log", 0.20),
    "MILK": (160, 122, "sqrt", 0.60, "linear", 1.60), "WOOL": (200, 105, "log", 0.20, "sq", 3.20),
    "FERTILIZER": (100, 200, "linear", 0.40, "linear", 0.40)}


def _rte_shape(f, x, T):
    x = max(0.0, x)
    if f == "linear":
        return x
    if f == "sq":
        return x * x
    if f == "sqrt":
        return _math.sqrt(x)
    if f == "log":
        return _math.log(1.0 + x)
    if f == "hinge":
        u = x / T
        return u + 8.0 * max(0.0, u - 1.0) ** 2
    return x


def _rte_price(item, inv):
    base, T, bf, bt, af, at = _RTE_PX[item]
    if inv < 10000:
        p = base + bt * base / _rte_shape(bf, T, T) * _rte_shape(bf, 10000 - inv, T)
    else:
        p = base - at * base / _rte_shape(af, T, T) * _rte_shape(af, inv - 10000, T)
    return max(1, int(round(p)))


RTE_DEFAULTS = {"ghost": True, "repair": True, "cash": True, "carry_ttl": 24, "sell_ahead": 36,
                "plant_trim": True}


class RTE(Chassis):
    def __init__(self, routes, ghosts, router=None, settings=None, rte=None, recm=None):
        super().__init__(routes, router, settings)
        self.ghosts = ghosts
        self.recm = recm if recm is not None else {}
        self.rte = dict(RTE_DEFAULTS)
        self.rte.update(rte or {})

    def act(self, observation, configuration=None):
        step = _step_of(observation)
        player = _int(_get(observation, "player", 0))
        st = self._state(player, step)
        view = _View(observation, player, self.cfg)
        self._inv0 = {k: _int(v) for k, v in dict(_get(_get(observation, "market", {}) or {}, "inventory", {}) or {}).items()}
        route = self.router(observation, step, st["router_state"])
        st["route"] = route
        raw = self._route_action(route, step)
        try:
            if self.rte.get("annex"):
                self._annex_plan(observation, view, st, route, step)
                if self.rte.get("yarn_skip") and st.get("yarn_excess", 0) > 0:
                    raw = dict(raw, market=[o for o in (raw.get("market") or [])
                                            if not (o and o[0] == "BUY_ANIMAL" and len(o) > 1 and o[1] == "SHEEP")])
            action = self._units(raw, view, st, route, step)
            if self.rte.get("sale"):
                self._sale(action, view, st, route, step)
            if self.rte["cash"]:
                self._market(action, view, st, route, step)
            if self.rte.get("annex"):
                self._annex_market(action, view, st, route, step)
            if st.get("annex_orders"):
                room = self.cfg["max_orders"] - len(action.get("market") or [])
                action["market"] = (action.get("market") or []) + st["annex_orders"][:max(0, room)]
                if room <= 0 or any(o[0] == "HIRE" for o in st["annex_orders"][room:]):
                    st["annex"]["hire_step"] = None
            action["market"] = (action.get("market") or [])[: self.cfg["max_orders"]]
            return action
        except Exception:
            self.diagnostics["layer_fallbacks"] += 1
            self._hand_align(raw, view)
            return raw

    # ---- units ------------------------------------------------------------------------------
    def _units(self, raw, view, st, route, step):
        tape = self.routes[route]
        ghost = self.ghosts.get(route)
        tape_units = [raw.get("farmer") or ["PASS"]] + list(raw.get("hands") or [])
        gpos = ghost[step] if ghost and step < len(ghost) else None
        intent = st.setdefault("intent", {})   # (x, y) -> crop the tape plants there
        out = []
        seeds_left = dict((k, _int(v)) for k, v in view.seeds.items())
        missions = st.setdefault("missions", {})
        st["seed_need"] = {}
        for i in list(missions):
            m = missions[i]
            if m["day"] != step // 24 or step - m["t0"] > self.rte.get("mission_ttl", 30) or i >= len(view.positions):
                del missions[i]
        an = st.get("annex") or {}
        ax = an.get("idx") if an.get("idx_day") == step // 24 else None
        reserved = set(an.get("tiles") or ())
        for p in reserved:
            intent[p] = None
        for i, pos in enumerate(view.positions):
            if not isinstance(pos, (list, tuple)):
                out.append(["PASS"]); continue
            pos = (int(pos[0]), int(pos[1]))
            if i == ax:
                out.append(self._rancher(view, st, i, pos, step)); continue
            j = i - 1 if ax is not None and i > ax else i   # tape unit index (the rancher is not on the tape)
            act = list(tape_units[j]) if j < len(tape_units) and tape_units[j] else ["PASS"]
            g = tuple(gpos[j]) if gpos and j < len(gpos) else None
            if self.rte.get("restock"):
                if i not in missions and act and act[0] in ("FEED", "CARE", "COLLECT_FERTILIZER") and (g is None or g == pos):
                    tl = _tile_at(view.tiles, pos)
                    if isinstance(tl, dict) and _get(tl, "kind") in ("COOP", "PASTURE") and _get(tl, "animal") is None                             and all(mm["target"] != pos for mm in missions.values()) and len(missions) < self.rte["restock"]:
                        animal = "GOOSE" if _get(tl, "kind") == "COOP" else self._pasture_animal(route, step, pos)
                        missions[i] = dict(target=pos, animal=animal, day=step // 24, t0=step, wait=0)
                if i in missions:
                    ma = self._mission_act(missions[i], i, pos, view)
                    if ma is not None:
                        out.append(ma); continue
                    del missions[i]
            if act and act[0] == "PLANT" and g is not None and len(act) > 1 and g not in reserved:
                intent[g] = act[1]
            if self.rte["ghost"] and g is not None and g != pos:
                out.append([self._toward(pos, g)]); continue
            if g is None and j >= len(tape_units):
                act = ["PASS"]
            tile = _tile_at(view.tiles, pos)
            if act[0] in ("PLANT", "DIG", "BUILD_COOP", "BUILD_PASTURE") and pos in reserved:
                act = ["PASS"]
            if act[0] == "PLANT" and len(act) > 1:
                if seeds_left.get(act[1], 0) > 0 and tile is None:
                    seeds_left[act[1]] -= 1
                    out.append(act); continue
                act = ["PASS"] if self.rte["plant_trim"] else act
            if self.rte["repair"] and (act[0] == "PASS" and tape_units[j][0] not in ("PASS",) if j < len(tape_units) else False
                                       or _is_noop(act, tile, view.inv(i), view.seeds, pos, view.board)) \
                    and act[0] not in MOVES:
                rep = self._repair(tile, pos, view.inv(i), seeds_left, intent)
                if rep is None and tile is None and self.rte.get("seed_catchup") and intent.get(pos)                         and seeds_left.get(intent[pos], 0) <= 0:
                    st["seed_need"][pos] = intent[pos]
                if rep:
                    if rep[0] == "PLANT":
                        seeds_left[rep[1]] -= 1
                    act = rep
            out.append(act)
        return {"farmer": out[0] if out else ["PASS"], "hands": out[1:],
                "market": [list(o) for o in (raw.get("market") or []) if o]}

    def _pasture_animal(self, route, step, pos):
        return self.rte.get("pasture_default", "COW")

    def _mission_act(self, m, i, pos, view):
        """Restock an empty coop/pasture: fetch the animal from the shed, walk back, PLACE it."""
        a, tgt = m["animal"], m["target"]
        tl = _tile_at(view.tiles, tgt)
        if not (isinstance(tl, dict) and _get(tl, "animal") is None):
            return None                     # filled (or gone): mission over
        inv = view.inv(i)
        if _int(_get(inv, a, 0)) > 0:
            if pos == tgt:
                return ["PLACE", a]
            return [self._toward(pos, tgt)]
        if _shed_adjacent(pos, view.board):
            if view.shed.get(a, 0) > 0:
                return ["PICKUP", a, 1]
            m["wait"] += 1
            return None if m["wait"] > 4 else ["PASS"]
        half = view.board // 2
        best = min(((x, y) for x in (half - 1, half) for y in (half - 1, half)),
                   key=lambda q: abs(q[0] - pos[0]) + abs(q[1] - pos[1]))
        return [self._toward(pos, best)]

    @staticmethod
    def _toward(pos, g):
        dx, dy = g[0] - pos[0], g[1] - pos[1]
        if abs(dx) >= abs(dy) and dx:
            return "EAST" if dx > 0 else "WEST"
        if dy:
            return "SOUTH" if dy > 0 else "NORTH"
        return "PASS"

    @staticmethod
    def _repair(tile, pos, inv, seeds, intent):
        if tile == "LOCKED":
            return None
        if tile is None:
            crop = intent.get(pos)
            if crop and seeds.get(crop, 0) > 0:
                return ["PLANT", crop]
            return None
        k = _get(tile, "kind")
        if k == "WEED":
            return ["DIG"]
        if k == "PLANT":
            if not _get(tile, "watered_today"):
                return ["WATER"]
            return None
        if _get(tile, "animal") is not None:
            if not _get(tile, "fed_today") and _int(_get(inv, "WHEAT", 0)) > 0:
                return ["FEED"]
            if _get(tile, "fertilizer_available"):
                return ["COLLECT_FERTILIZER"]
            if not _get(tile, "cared_today") and _get(tile, "fed_today"):
                return ["CARE"]
        return None

    # ---- annex: DSM's shop reactions that the tape's world did not have ----------------------
    # A yarn store that opens on day 12-18 makes DSM add ~6/3/1 sheep. When our world has more
    # yarn stores than the tape's world had by the same slot, an extra hand (hired after the tape's
    # hires, so tape unit indices shift past it) runs that many sheep on reserved filler tiles.
    def _tape_shops(self, route):
        return self.rte.get("tape_shops") or []

    def _tape_grid(self, route, day):
        return None

    def _annex_plan(self, observation, view, st, route, step):
        an = st.setdefault("annex", {"tiles": [], "want": 0, "idx": None, "idx_day": -1, "hire_step": None,
                                     "fert": 0, "nshops": 0})
        shops = list(_get(_get(observation, "town", {}) or {}, "unlocked_shops", []) or [])
        day = step // 24
        if len(shops) > an["nshops"]:
            an["nshops"] = len(shops)
            k = len(shops) - 1
            table = self.rte["annex"]
            rec = self._tape_shops(route)[:len(shops)]
            ours, theirs = shops.count("YARN_STORE"), rec.count("YARN_STORE")
            st["yarn_excess"] = max(0, theirs - ours) if day >= 12 else 0
            if 3 <= k < 3 + len(table) and ours > theirs and shops[k] == "YARN_STORE":
                add = min(int(table[k - 3]), self.rte.get("annex_max", 7) - an["want"])
                if add > 0 and self.rte.get("annex_econ", 1):
                    add = self._annex_size(observation, view, shops, day, add)
                if add > 0:
                    an["want"] += add
                    self._annex_tiles(view, st, route, step, add)
        if an["idx"] is not None and an["idx_day"] != day:
            an["idx"] = None
        if step % 24 == 0 and an["tiles"]:
            keep = []
            for p in an["tiles"]:
                c = _tile_class(_tile_at(view.tiles, p))
                if c in ("SHEEP", "PASTURE0") or day - an.get("since", {}).get(p, day) < 2:
                    keep.append(p)
            an["tiles"] = keep
        # a hire sent last step, last in the order list: if the day's hire count reached what we
        # expected, every hire filled and the rancher is the last unit
        if an.get("hire_step") == step - 1 and an["idx"] is None:
            if step // 24 == (step - 1) // 24 and view.hires_today >= an.get("hires_expect", 1e9):
                an["idx"], an["idx_day"] = len(view.positions) - 1, day
                an["picked"] = 0
            an["hire_step"] = None

    def _annex_size(self, observation, view, shops, day, cap):
        """Extra sheep that maximise projected wool profit to the end of the season: daily wool
        demand 1 + 12 per yarn store, supply 4/3 per cared sheep (ours) and `annex_opp_rate` per
        opponent sheep, all sold as produced at the price curve; costs: sheep, feed, the extra hire."""
        farms = _get(observation, "farms", []) or []
        me = _int(_get(observation, "player", 0))
        def sheep(f):
            return sum(1 for row in (_get(f, "tiles", []) or []) for t in row
                       if isinstance(t, dict) and _get(t, "animal") == "SHEEP")
        own = sheep(farms[me]) if me < len(farms) else 0
        opp = sheep(farms[1 - me]) if len(farms) > 1 else 0
        inv0 = self._inv0.get("WOOL", 10000)
        demand = 1 + 12 * shops.count("YARN_STORE")
        wheat = max(1, view.prices.get("WHEAT", 30))
        hire = _fib(self.rte.get("annex_hire_n", 12))
        best, best_v = 0, 0.0
        for n in range(cap + 1):
            inv, rev_n, v = float(inv0), 0.0, 0.0
            for d in range(day, 30):
                extra = n * 4.0 / 3.0 if d >= day + 5 else 0.0
                base = own * 4.0 / 3.0 + opp * self.rte.get("annex_opp_rate", 1.2)
                inv += base + extra - demand
                p = _rte_price("WOOL", int(inv))
                rev_n += (own * 4.0 / 3.0 + extra) * p
            if n == 0:
                base_rev = rev_n
                continue
            v = rev_n - base_rev - n * (ANIMAL_COST["SHEEP"] + wheat * (30 - day)) - hire * (30 - day)
            if v > best_v:
                best, best_v = n, v
        return best

    def _annex_tiles(self, view, st, route, step, n):
        """n more pasture tiles: filler tiles (wheat/carrot/empty/weed now and in the tape's future
        grids), grown as one compact cluster from the free tile nearest the shed."""
        an = st["annex"]
        half = view.board // 2
        day = step // 24
        taken = set(an["tiles"])
        ok = {}
        for y, row in enumerate(view.tiles):
            for x, t in enumerate(row):
                if (x, y) in taken or t == "LOCKED" or _shed_adjacent((x, y), view.board):
                    continue
                c = _tile_class(t)
                if c not in ("EMPTY", "WEED", "WHEAT", "CARROT"):
                    continue
                filler, seen = 0, 0
                for d in range(day + 1, 30):
                    g = self._tape_grid(route, d)
                    if g is None:
                        continue
                    seen += 1
                    filler += g[y * view.board + x] in ".wWC"
                frac = filler / seen if seen else 1.0
                if frac < self.rte.get("annex_filler", 0.8):
                    continue
                ready = c in ("EMPTY", "WEED") or (_int(_get(t, "yield_units", 0)) > 0 and day - _int(_get(t, "planted_day", day)) >= 2)
                ok[(x, y)] = (not ready, abs(x - half + 0.5) + abs(y - half + 0.5))
        chosen = []
        while ok and len(chosen) < n:
            pool = [p for p in ok if any(abs(p[0] - q[0]) + abs(p[1] - q[1]) == 1 for q in chosen + list(taken))] or list(ok)
            p = min(pool, key=lambda p: ok[p])
            chosen.append(p); del ok[p]
        an["tiles"] += chosen
        for p in chosen:
            an.setdefault("since", {})[p] = day

    def _annex_market(self, action, view, st, route, step):
        an = st.get("annex") or {}
        st["annex_orders"] = []
        if not an.get("tiles"):
            return
        day, hour = step // 24, step % 24
        tiles = an["tiles"]
        live = sum(1 for p in tiles if _get(_tile_at(view.tiles, p) or {}, "animal") == "SHEEP") if tiles else 0
        orders = []
        # sell wool as it arrives (the tape's own SELL WOOL orders just find less stock)
        wool = view.shed.get("WOOL", 0) - sum(_int(o[2]) for o in action.get("market") or [] if o and o[0] == "SELL" and len(o) >= 3 and o[1] == "WOOL")
        if wool > 0 and view.prices.get("WOOL", 0) >= 2:
            orders.append(["SELL", "WOOL", wool])
        if an["fert"] > 0 and hour == 0 and view.shed.get("FERTILIZER", 0) > 0:
            q = min(an["fert"], view.shed.get("FERTILIZER", 0)); an["fert"] -= q
            orders.append(["SELL", "FERTILIZER", q])
        hired = an["idx"] is not None and an["idx_day"] == day
        pending = an.get("hire_step") == step
        if not hired and not pending and hour >= self.rte.get("annex_hour", 0) and hour <= 20:
            tape_hires = sum(1 for o in action.get("market") or [] if o and o[0] == "HIRE")
            cost = _fib(view.hires_today + tape_hires)
            if view.money >= cost + self.rte.get("annex_floor", 0) + sum(_fib(view.hires_today + q) for q in range(tape_hires)):
                orders.append(["HIRE"])
                an["hire_step"], an["hires_expect"] = step, view.hires_today + tape_hires + 1
                sheep_need = len(tiles) - live - view.shed.get("SHEEP", 0) - view.in_hands("SHEEP")
                money = view.money - cost
                if sheep_need > 0:
                    q = min(sheep_need, int(max(0, money - self.rte.get("annex_floor", 0)) // ANIMAL_COST["SHEEP"]))
                    if q > 0:
                        orders.append(["BUY_ANIMAL", "SHEEP", q]); money -= q * ANIMAL_COST["SHEEP"]
        # the rancher's wheat pickup this step is bought back at once, so the tape's feed stock is untouched
        if an.get("wheat_taken"):
            orders.append(["BUY_PRODUCT", "WHEAT", an["wheat_taken"]])
            an["wheat_taken"] = 0
        st["annex_orders"] = orders

    def _rancher(self, view, st, i, pos, step):
        an = st["annex"]
        inv = view.inv(i)
        day = step // 24
        tiles = an["tiles"]
        board = view.board
        if _shed_adjacent(pos, board) and an.get("picked", 0) < 3:
            hungry = sum(1 for p in tiles if _get(_tile_at(view.tiles, p) or {}, "animal") is not None
                         and not _get(_tile_at(view.tiles, p), "fed_today"))
            empty = sum(1 for p in tiles if _tile_class(_tile_at(view.tiles, p)) not in ("SHEEP", "COW", "GOOSE"))
            nw = hungry + min(empty, view.shed.get("SHEEP", 0) + _int(inv.get("SHEEP", 0))) - _int(inv.get("WHEAT", 0))
            ns = min(empty, view.shed.get("SHEEP", 0)) - _int(inv.get("SHEEP", 0))
            an["picked"] = an.get("picked", 0) + 1
            if nw > 0 and view.shed.get("WHEAT", 0) > 0:
                q = min(nw, view.shed.get("WHEAT", 0))
                an["wheat_taken"] = an.get("wheat_taken", 0) + q
                return ["PICKUP", "WHEAT", q]
            if ns > 0:
                return ["PICKUP", "SHEEP", ns]
            an["picked"] = 3
        best, bk = None, None
        for p in tiles:
            tile = _tile_at(view.tiles, p)
            w = self._annex_work(tile, inv, day)
            if w is None:
                continue
            if p == pos:
                if w == "COLLECT_FERTILIZER":
                    an["fert"] += 1
                return [w] if w != "PLACE" else ["PLACE", "SHEEP"]
            # hungry animals first (two unfed nights and they escape), then setup, then care/harvest
            pri = 0 if w == "FEED" else 1 if w in ("DIG", "HARVEST", "BUILD_PASTURE", "PLACE") and _tile_class(tile) != "SHEEP"                 else 2 if w == "CARE" else 3
            k = (pri, abs(p[0] - pos[0]) + abs(p[1] - pos[1]))
            if bk is None or k < bk:
                best, bk = p, k
        if best is not None:
            return [self._toward(pos, best)]
        return ["PASS"]

    def _annex_work(self, tile, inv, day):
        c = _tile_class(tile)
        if c == "WEED":
            return "DIG"
        if c in ("WHEAT", "CARROT"):
            ripe = _int(_get(tile, "yield_units", 0)) > 0 and day - _int(_get(tile, "planted_day", day)) >= 2
            return "HARVEST" if ripe else "DIG"
        if c == "EMPTY":
            return "BUILD_PASTURE"
        if c == "PASTURE0":
            return "PLACE" if _int(inv.get("SHEEP", 0)) > 0 else None
        if c == "SHEEP":
            if not _get(tile, "fed_today"):
                return "FEED" if _int(inv.get("WHEAT", 0)) > 0 else None
            if not _get(tile, "cared_today"):
                return "CARE"
            if _int(_get(tile, "yield_units", 0)) > 0:
                return "HARVEST"
            if _get(tile, "fertilizer_available") and self.rte.get("annex_fert", 1):
                return "COLLECT_FERTILIZER"
        return None

    # ---- sale layer ---------------------------------------------------------------------------
    _PREMIUM = ("STRAWBERRY", "MELON", "MILK", "WOOL", "EGG", "TOMATO", "CARROT")

    def _sale(self, action, view, st, route, step):
        """lead k: sell now what the tape plans to SELL in (step, step+k]; eager: sell all premium
        shed stock now. Tape SELLs later find less stock and fill less (no double selling)."""
        mode, k = self.rte["sale"], self.rte.get("sale_k", 1)
        market = action.setdefault("market", [])
        have = dict(view.shed)
        for o in market:
            if o and o[0] == "SELL" and len(o) >= 3:
                have[o[1]] = have.get(o[1], 0) - _int(o[2])
        items = self.rte.get("sale_items") or self._PREMIUM
        for item in items:
            avail = have.get(item, 0)
            if avail <= 0 or view.prices.get(item, 0) < self.rte.get("sale_min", 2):
                continue
            if mode == "lead":
                q = min(avail, self.future_sells(route, item, step + 1) - self.future_sells(route, item, step + 1 + k))
            else:
                q = avail
            if q > 0:
                self._add_sell(action, item, q, 99)

    # ---- market -----------------------------------------------------------------------------
    def _reconcile(self, view, st, step):
        """Carry = what we asked for last step minus what the observation shows actually filled.
        Fixed-price buys are measured exactly from seeds/shed/hires/land deltas; product buys use
        last step's simulated fill."""
        prev = st.get("prev")
        carry = {}
        if not prev or prev["step"] != step - 1:
            st["carry"] = carry
            return carry
        same_day = step // 24 == prev["step"] // 24
        for key, want in prev["sent"].items():
            op, item = key
            if op == "BUY_SEED":
                got = _int(view.seeds.get(item, 0)) - prev["seeds"].get(item, 0) + prev["plants"].get(item, 0)
            elif op == "BUY_ANIMAL":
                got = view.shed.get(item, 0) - prev["shed"].get(item, 0) + prev["picks"].get(item, 0)
            elif op == "HIRE":
                if not same_day:
                    continue
                got = view.hires_today - prev["hires"]
            elif op == "BUY_LAND":
                got = view.quadrants - prev["quads"]
            else:
                got = prev["sim_fill"].get(key, want)
            left = want - max(0, got)
            if left <= 0:
                continue
            exp = prev["exp"].get(key, prev["step"] + self.rte["carry_ttl"])
            if op == "HIRE":
                exp = (step // 24) * 24 + 23
            if exp >= step:
                carry[key] = (left, exp)
        st["carry"] = carry
        return carry

    def _hire_reserve(self, view, route, step, orders, carry_cost=0.0):
        """Cash to hold back now so the tape's hires up to hour 2 of the next day still fill, given
        that we are `deficit` poorer than the recorded game: max over hire steps of
        (hire cost there) - (recorded cash there - deficit). Zero when we are not behind."""
        tape = self.routes[route]
        rec = self.recm.get(route)
        if not rec or step >= len(rec):
            return 0.0
        deficit = rec[step] - view.money + carry_cost
        if deficit <= 0:
            return 0.0
        end = min(len(tape), len(rec), (step // 24 + 1) * 24 + 3)
        hires = view.hires_today + sum(1 for o in orders if o and o[0] == "HIRE")
        day = step // 24
        need = 0.0
        for t in range(step + 1, end):
            if t // 24 != day:
                day = t // 24
                hires = 0
            c = 0.0
            for o in (tape[t].get("market") or []) if isinstance(tape[t], dict) else []:
                if o and o[0] == "HIRE":
                    c += _fib(hires)
                    hires += 1
            if c > 0:
                need = max(need, c - (rec[t] - deficit))
        return max(0.0, need)

    def _feed_reserve(self, view, route, step):
        """Cash to keep for feed wheat: tomorrow's feed shortfall (animals on the farm minus wheat
        in the shed and unit inventories), priced at the current wheat price, capped by what the
        tape itself plans to buy within `feed_guard` steps (a tape that grows its own feed needs none)."""
        h = self.rte.get("feed_guard", 0)
        if not h:
            return 0.0
        tape = self.routes[route]
        planned = 0
        for t in range(step, min(len(tape), step + h + 1)):
            for o in (tape[t].get("market") or []) if isinstance(tape[t], dict) else []:
                if o and o[0] == "BUY_PRODUCT" and len(o) >= 3 and o[1] == "WHEAT":
                    planned += _int(o[2])
        if planned <= 0:
            return 0.0
        rec = self.recm.get(route)
        if self.rte.get("feed_behind", 1) and rec and step < len(rec) and view.money >= rec[step]:
            return 0.0
        animals = 0
        for row in view.tiles:
            for t in row:
                if isinstance(t, dict) and _get(t, "animal") is not None:
                    animals += 1
        have = view.shed.get("WHEAT", 0) + sum(_int(i.get("WHEAT", 0)) for i in view.invs)
        short = min(planned, max(0, animals * self.rte.get("feed_days", 1) - have))
        return short * max(1, view.prices.get("WHEAT", 25))

    def _still_needed(self, route, key, step):
        """A carried seed/animal buy is only worth making while the tape still uses that item
        (PLANT crop / PICKUP animal) within the carry window."""
        op, item = key
        if op not in ("BUY_SEED", "BUY_ANIMAL"):
            return True
        tape = self.routes[route]
        use = "PLANT" if op == "BUY_SEED" else "PICKUP"
        for t in range(step, min(len(tape), step + self.rte["carry_ttl"])):
            a = tape[t] if isinstance(tape[t], dict) else {}
            for u in [a.get("farmer") or ["PASS"]] + list(a.get("hands") or []):
                if u and u[0] == use and len(u) > 1 and u[1] == item:
                    return True
        return False

    def _spare_cash(self, view, route, step, orders, horizon=6):
        """Cash beyond this step's tape orders and the tape's fixed-price buys/hires over the next
        `horizon` steps (a carry must not starve the tape's own schedule)."""
        tape = self.routes[route]
        need = 0.0
        hires = view.hires_today
        for t in range(step, min(len(tape), step + horizon + 1)):
            a = orders if t == step else ((tape[t].get("market") or []) if isinstance(tape[t], dict) else [])
            if t % 24 == 0 and t != step:
                hires = 0
            for o in a:
                if not o:
                    continue
                if o[0] == "HIRE":
                    need += _fib(hires); hires += 1
                elif o[0] == "BUY_SEED" and len(o) >= 3:
                    need += SEED_PRICE.get(o[1], 0) * _int(o[2])
                elif o[0] == "BUY_ANIMAL" and len(o) >= 3:
                    need += ANIMAL_COST.get(o[1], 0) * _int(o[2])
                elif o[0] == "BUY_PRODUCT" and len(o) >= 3:
                    need += view.prices.get(o[1], 0) * _int(o[2])
        return view.money - need

    def _market(self, action, view, st, route, step):
        carry = self._reconcile(view, st, step)
        carry = {k: v for k, v in carry.items() if self._still_needed(route, k, step)}
        st["carry"] = carry
        orders = [list(o) for o in action["market"]]
        tape_n = len(orders)
        room = self._spare_cash(view, route, step, orders)
        for (op, item), (q, _) in carry.items():
            if op in ("HIRE", "BUY_LAND"):
                orders += [[op]] * q
            elif op == "BUY_PRODUCT":
                orders.append([op, item, q])
            else:
                c = SEED_PRICE.get(item, 0) if op == "BUY_SEED" else ANIMAL_COST.get(item, 0)
                n = min(q, int(room // c)) if c > 0 else 0
                if n > 0:
                    room -= n * c
                    orders.append([op, item, n])
        if self.rte.get("restock"):
            need = {}
            for m in st.get("missions", {}).values():
                need[m["animal"]] = need.get(m["animal"], 0) + 1
            held = {}
            for inv in view.invs:
                for k2, v2 in inv.items():
                    held[k2] = held.get(k2, 0) + _int(v2)
            for a, n in need.items():
                q = n - view.shed.get(a, 0) - held.get(a, 0)
                q -= sum(_int(o[2]) for o in orders if o[0] == "BUY_ANIMAL" and len(o) >= 3 and o[1] == a)
                c = ANIMAL_COST.get(a, 1e18)
                q = min(q, int(room // c))
                if q > 0:
                    room -= q * c
                    orders.append(["BUY_ANIMAL", a, q])
        if self.rte.get("seed_catchup"):
            need = {}
            for crop in st.get("seed_need", {}).values():
                need[crop] = need.get(crop, 0) + 1
            for crop, n in need.items():
                q = n - _int(view.seeds.get(crop, 0))
                q -= sum(_int(o[2]) for o in orders if o[0] == "BUY_SEED" and len(o) >= 3 and o[1] == crop)
                c = SEED_PRICE.get(crop, 1e18)
                q = min(q, int(room // c))
                if q > 0:
                    room -= q * c
                    orders.append(["BUY_SEED", crop, q])
        fills = {}
        carry_cost = 0.0
        for (op, item), (q, _) in carry.items():
            carry_cost += q * (SEED_PRICE.get(item, 0) if op == "BUY_SEED" else ANIMAL_COST.get(item, 0) if op == "BUY_ANIMAL"
                               else view.prices.get(item, 0) if op == "BUY_PRODUCT" else 0)
        reserve = self._hire_reserve(view, route, step, orders, carry_cost) if self.rte.get("hire_reserve", 1) else 0.0
        feed = self._feed_reserve(view, route, step)
        reserve += feed
        want = {}
        for o in orders:
            if o[0] in ("HIRE", "BUY_LAND"):
                want[(o[0], "")] = want.get((o[0], ""), 0) + 1
            elif o[0] in ("BUY_SEED", "BUY_ANIMAL", "BUY_PRODUCT") and len(o) >= 3:
                want[(o[0], o[1])] = want.get((o[0], o[1]), 0) + max(0, _int(o[2]))
        # simulate; with trim=True deferrable buys keep `reserve` cash back (the order is cut)
        def sim(orders, trim=False):
            money = view.money
            shed = dict(view.shed)
            inv = {}
            hires = view.hires_today
            quads = view.quadrants
            filled, short = [], []
            fills.clear()
            fr = [feed]   # feed reserve still to cover (wheat bought in this sim reduces it)
            for o in orders:
                op = o[0]
                if op == "HIRE":
                    c = _fib(hires)
                    if trim and fr[0] > 0 and money - c < fr[0]:
                        o[0] = "HOLD_HIRE"; short.append(["HIRE", "", 1]); continue
                    if money >= c:
                        money -= c; hires += 1; filled.append(o)
                    else:
                        short.append(["HIRE", "", 1])
                    continue
                if op == "BUY_LAND":
                    extra = quads - 1
                    c = LAND_PRICES[extra] if 0 <= extra < len(LAND_PRICES) else 1e18
                    if trim and money - c < reserve - feed + fr[0]:
                        o[0] = "HOLD_LAND"; short.append(["BUY_LAND", "", 1]); continue
                    if money >= c:
                        money -= c; quads += 1; filled.append(o)
                    else:
                        short.append(["BUY_LAND", "", 1])
                    continue
                if len(o) < 3:
                    filled.append(o); continue
                item, q = o[1], max(0, _int(o[2]))
                n = 0
                if op == "SELL" and item in _RTE_PX:
                    while n < q and shed.get(item, 0) > 0:
                        i0 = inv.get(item, self._inv0.get(item, 10000))
                        p = _rte_price(item, i0)
                        money += p; shed[item] -= 1; n += 1
                        if p > 1:
                            inv[item] = i0 + 1
                    filled.append(o); continue
                if op == "BUY_SEED":
                    c = SEED_PRICE.get(item, 1e18)
                    rs = reserve - feed + (0.0 if item == "WHEAT" else fr[0])   # wheat seed is feed too
                    while n < q and money >= c and not (trim and money - c < rs):
                        money -= c; n += 1
                    if trim:
                        o[2] = n
                elif op == "BUY_ANIMAL":
                    c = ANIMAL_COST.get(item, 1e18)
                    while n < q and money >= c and not (trim and money - c < reserve - feed + fr[0]):
                        money -= c; n += 1
                    if trim:
                        o[2] = n
                elif op == "BUY_PRODUCT" and item in _RTE_PX:
                    while n < q:
                        i0 = inv.get(item, self._inv0.get(item, 10000))
                        p = _rte_price(item, i0 - 1)
                        if money < p:
                            break
                        money -= p; inv[item] = i0 - 1; n += 1
                        shed[item] = shed.get(item, 0) + 1
                        if item == "WHEAT":
                            fr[0] = max(0.0, fr[0] - p)
                else:
                    filled.append(o); continue
                filled.append(o)
                fills[(op, item)] = fills.get((op, item), 0) + n
                if n < q:
                    short.append([op, item, q - n])
            return money, short
        money, short = sim(orders)
        if short and self.rte["sell_ahead"] > 0:
            need = 0.0
            for s in short:
                if s[0] == "HIRE":
                    need += _fib(view.hires_today + 1)
                elif s[0] == "BUY_LAND":
                    need += LAND_PRICES[min(view.quadrants - 1, 2)]
                elif s[0] == "BUY_SEED":
                    need += SEED_PRICE.get(s[1], 0) * s[2]
                elif s[0] == "BUY_ANIMAL":
                    need += ANIMAL_COST.get(s[1], 0) * s[2]
                else:
                    need += view.prices.get(s[1], 0) * s[2]
            need -= money
            sold = {}
            for o in orders:
                if o[0] == "SELL" and len(o) >= 3:
                    sold[o[1]] = sold.get(o[1], 0) + _int(o[2])
            extra = []
            h = self.rte["sell_ahead"]
            for item in PRODUCTS:
                planned = self.future_sells(route, item, step + 1) - self.future_sells(route, item, step + 1 + h)
                avail = min(planned, view.shed.get(item, 0) - sold.get(item, 0))
                px = view.prices.get(item, 0)
                if avail > 0 and px >= 2:
                    extra.append((-px, item, avail, px))
            extra.sort()
            for _, item, avail, px in extra:
                if need <= 0:
                    break
                q = min(avail, int(-(-need // px)))
                merged = False
                for o in orders:
                    if o[0] == "SELL" and len(o) >= 3 and o[1] == item:
                        o[2] = _int(o[2]) + q; merged = True; break
                if not merged:
                    orders.insert(0, ["SELL", item, q])
                need -= q * px
            money, short = sim(orders)
        if reserve > 0:
            if feed > 0 and self.rte.get("feed_first", 1):
                # feed wheat buys go ahead of hires and deferrable buys
                orders.sort(key=lambda o: 0 if (o[0] == "BUY_PRODUCT" and len(o) > 1 and o[1] == "WHEAT") or o[0] == "SELL" else 1)
            sim(orders, trim=True)
            orders = [o for o in orders if o[0] not in ("HOLD_LAND", "HOLD_HIRE") and not (len(o) >= 3 and o[0].startswith("BUY") and _int(o[2]) <= 0)]
        orders = orders[: self.cfg["max_orders"]]
        sent = want
        sim(orders)
        plants, picks = {}, {}
        units = [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])
        for i, u in enumerate(units[:len(view.positions)]):
            if u and u[0] == "PLANT" and len(u) > 1:
                plants[u[1]] = plants.get(u[1], 0) + 1
            elif u and u[0] == "PICKUP" and len(u) > 1 and u[1] in ANIMAL_COST and \
                    _shed_adjacent(view.positions[i], view.board):
                picks[u[1]] = picks.get(u[1], 0) + max(1, _int(u[2]) if len(u) > 2 else 1)
        for k in picks:
            picks[k] = min(picks[k], view.shed.get(k, 0))
        st["prev"] = dict(step=step, sent=sent, seeds={k: _int(v) for k, v in view.seeds.items()},
                          shed=dict(view.shed), hires=view.hires_today, quads=view.quadrants,
                          plants=plants, picks=picks, sim_fill=dict(fills),
                          exp={k: v[1] for k, v in carry.items()})
        action["market"] = orders


# --------------------------------------------------------------------------- sub 59: DSM tape library router
_GCODE = {"EMPTY": ".", "LOCKED": "#", "WEED": "w", "WHEAT": "W", "CARROT": "C", "TOMATO": "T",
          "STRAWBERRY": "S", "MELON": "M", "GOOSE": "g", "COW": "c", "SHEEP": "s", "COOP0": "o", "PASTURE0": "p"}


def _tile_class(t):
    if t is None:
        return "EMPTY"
    if t == "LOCKED":
        return "LOCKED"
    k = _get(t, "kind")
    if k == "PLANT":
        return _get(t, "crop")
    if k == "WEED":
        return "WEED"
    if k in ("COOP", "PASTURE"):
        return _get(t, "animal") or ("COOP0" if k == "COOP" else "PASTURE0")
    return str(k)


def _grid_code(tiles):
    return "".join(_GCODE.get(_tile_class(t), "?") for row in tiles for t in row)


class _LazyPkg:
    """Decodes one tape package on first use; routes/ghosts/recm views share the cache."""

    def __init__(self, blobs):
        self.blobs = blobs
        self.cache = {}

    def get(self, k):
        p = self.cache.get(k)
        if p is None:
            p = json.loads(zlib.decompress(base64.b85decode(self.blobs[k])))
            self.cache[k] = p
        return p


class _LazyField(dict):
    def __init__(self, pkgs, field):
        super().__init__()
        self.pkgs, self.field = pkgs, field

    def __missing__(self, k):
        v = self.pkgs.get(k)[self.field]
        self[k] = v
        return v

    def __contains__(self, k):
        return k in self.pkgs.blobs

    def get(self, k, default=None):
        return self[k] if k in self.pkgs.blobs else default


class LibRTE(RTE):
    """RTE over a DSM tape library. meta[k] = {shops, grids{day: code}, margin}. The route is
    re-chosen on shop-reveal days: longest matching recorded shop prefix, then the tape whose
    recorded day-start farm is most similar to ours (hysteresis `keep`)."""

    def __init__(self, blobs, meta, settings=None, rte=None, keep=0.03):
        pk = _LazyPkg(blobs)
        super().__init__({}, _LazyField(pk, "ghost"), router=None, settings=settings,
                         rte=rte, recm=_LazyField(pk, "recm"))
        self.routes = _LazyField(pk, "tape")   # Chassis copies routes eagerly; keep them lazy
        self.meta = meta
        self.keep = keep
        self.default = self.rte.get("default") or self._medoid(meta)
        self.router = self._route

    def _tape_shops(self, route):
        return (self.meta.get(route) or {}).get("shops", [])

    def _tape_grid(self, route, day):
        return (self.meta.get(route) or {}).get("grids", {}).get(str(day))

    def _pasture_animal(self, route, step, pos):
        grids = (self.meta.get(route) or {}).get("grids", {})
        idx = pos[1] * 10 + pos[0]
        for d in range(step // 24, -1, -1):
            g = grids.get(str(d))
            if g and idx < len(g) and g[idx] in "cs":
                return "COW" if g[idx] == "c" else "SHEEP"
        return self.rte.get("pasture_default", "COW")

    @staticmethod
    def _medoid(meta, day="3"):
        """Tape whose recorded day-3 farm agrees most with the others (a typical opening)."""
        keys = [k for k in meta if day in meta[k]["grids"]]
        if not keys:
            return max(meta, key=lambda k: meta[k]["margin"])
        cols = list(zip(*[meta[k]["grids"][day] for k in keys]))
        mode = [max(set(c), key=c.count) for c in cols]
        return max(keys, key=lambda k: (sum(a == b for a, b in zip(meta[k]["grids"][day], mode)), meta[k]["margin"]))

    def _route(self, observation, step, rs):
        if "route" not in rs:
            rs["route"] = self.default
        at = self.rte.get("switch_at", [72, 144, 216, 288, 360, 432, 504, 576, 648])
        if step in at and rs.get("at") != step:
            rs["at"] = step
            shops = list(_get(_get(observation, "town", {}) or {}, "unlocked_shops", []) or [])
            player = _int(_get(observation, "player", 0))
            farm = (_get(observation, "farms", []) or [{}])[player]
            code = _grid_code(_get(farm, "tiles", []) or [])
            money = float(_get(farm, "money", 0.0) or 0.0)
            day = str(step // 24)
            best, best_key, cur_key = None, None, None
            for k, m in self.meta.items():
                rec = m["shops"]
                n = 0
                while n < len(shops) and n < len(rec) and rec[n] == shops[n]:
                    n += 1
                if self.rte.get("suffix") is not None and n < len(shops):
                    # exact prefix n, then: do the tape's next shops contain the shops we saw after it?
                    pool = list(rec[n:len(shops) + self.rte["suffix"]])
                    ov = 0
                    for sh in shops[n:]:
                        if sh in pool:
                            pool.remove(sh); ov += 1
                    n = n * 16 + ov
                elif self.rte.get("suffix") is not None:
                    n = n * 16
                if self.rte.get("classes"):
                    # DSM reacts to what a shop demands, not its name: match the class sequence
                    # first, exact names second
                    cls = self.rte["classes"]
                    c = 0
                    while c < len(shops) and c < len(rec) and cls.get(rec[c], rec[c]) == cls.get(shops[c], shops[c]):
                        c += 1
                    n = c * 16 + n
                if self.rte.get("late") and len(shops) > self.rte["late"]:
                    # past the first `late` shops DSM reacts to what opened (sheep for a yarn store,
                    # berries, carrots): exact prefix up to `late`, then overlap of the later shops
                    L = self.rte["late"]
                    pool = list(rec[L:len(shops) + self.rte.get("late_slack", 0)])
                    ov = 0
                    for sh in shops[L:]:
                        if sh in pool:
                            pool.remove(sh); ov += 1
                    n = min(n, L) * 16 + ov
                elif self.rte.get("late"):
                    n = n * 16
                if self.rte.get("multiset"):
                    # shop-set overlap with the tape's first len(shops) shops, then ordered prefix
                    pool = list(rec[:len(shops)])
                    ov = 0
                    for sh in shops:
                        if sh in pool:
                            pool.remove(sh); ov += 1
                    n = ov * 16 + n if self.rte["multiset"] == 1 else ov * 16 + min(n, self.rte["multiset"])
                g = m["grids"].get(day)
                sim = sum(a == b for a, b in zip(code, g)) / 100.0 if g else 0.0
                bucket = self.rte.get("sim_bucket", 0.0)
                afford = (m.get("tag", 0),) if self.rte.get("prefer_tag") else ()
                if self.rte.get("afford"):
                    rec = m.get("m144", {}).get(str(step))
                    afford += (int(rec is None or rec <= money + self.rte["afford"]),)
                rank = self.rte.get("rank")
                if rank == "margin":
                    key = (n,) + afford + (m["margin"], sim)
                elif rank == "money":
                    key = (n,) + afford + (m.get("money", m["margin"]), sim)
                elif self.rte.get("asset_match", 1):
                    miss = sum(1 for a, b in zip(code, g) if a in "gcsopSTM" and a != b) if g else 100
                    key = (n,) + afford + (-miss, round(sim / bucket) if bucket else sim, m["margin"])
                else:
                    key = (n,) + afford + (round(sim / bucket) if bucket else sim, m["margin"])
                if k == rs["route"]:
                    cur_key = key
                if best_key is None or key > best_key:
                    best, best_key = k, key
            if self.rte.get("rank") in ("margin", "money"):
                if cur_key is not None and cur_key[0] >= best_key[0] and self.rte.get("stick"):
                    best = rs["route"]   # current tape still matches the full prefix: keep it
            elif cur_key is not None and cur_key[:-2] >= best_key[:-2] and cur_key[-2] >= best_key[-2] - self.keep:
                best = rs["route"]
            rs["route"] = best
        return rs["route"]
