"""
Kaggriculture Champion Agent - Submission 6
(The Grand Agrarian Master)

Key Architectural Innovations:
1. Mid-Game Land Expansion (Day 11, NE Quadrant):
   - Days 0-10: Operates a compact, high-yield 21-Melon core in the NW quadrant.
   - Day 11: Melon harvest injects ~$30k cash. Immediately issues BUY_LAND to unlock
     the NE quadrant (x: 5..9, y: 0..4) for $1,000, doubling farm size to 50 tiles (46 crop tiles).
2. Balanced 2-Coop + 2-Pasture Livestock Hub:
   - Coops: (3, 4) and (4, 3) -> 2 Geese (2 Eggs/day @ $70-$80 + care bonuses).
   - Pastures: (3, 3) and (2, 3) -> 2 Cows (4 Milk every 2 days @ $250+ + care bonuses).
   - Prevents the Milk glut that penalized 3-cow setups against rival bots, while monopolizing
     lucrative Egg town demand.
3. Town Shop-Aware Multi-Harvest Cash Crops:
   - On Day 11, scans unlocked town shops. If berry-demanding shops (Brunch Spot, Ice Cream,
     Smoothie) are present, dedicates a block of NE land to Strawberries (4 ongoing harvests @ $250-$330).
   - Dedicated rapid Carrot cycles across remaining tiles.
4. Extended Late-Game Planting (Up to Day 27):
   - Eliminates the 5-day barren freeze. Carrots take 2-3 days and can be planted through Day 27,
     yielding on Day 29 for terminal liquidation.
5. Persistent Spatial Routing & Scaled Labor:
   - Workers maintain persistent target commitment until task completion.
   - Scales from 4 hands (Days 0-10) to 6-7 hands (Days 11-27) to service 50 tiles.
"""

import math
from typing import Dict, List, Tuple, Any, Optional, Set

BOARD_SIZE = 10
TURNS_PER_DAY = 24
TOTAL_DAYS = 30
SHED_CAPACITY = 100

CROPS = {
    "WHEAT": {"seed": 10, "first_yield_day": 2, "max_yield_day": 4, "interval": 0, "max_yield": 6, "unfert_max_yield": 4, "ongoing": False, "base_price": 25},
    "CARROT": {"seed": 20, "first_yield_day": 2, "max_yield_day": 3, "interval": 0, "max_yield": 4, "unfert_max_yield": 3, "ongoing": False, "base_price": 35},
    "TOMATO": {"seed": 50, "first_yield_day": 8, "max_yield_day": 8, "interval": 1, "max_yield": 4, "unfert_max_yield": 4, "ongoing": True, "base_price": 60},
    "STRAWBERRY": {"seed": 100, "first_yield_day": 10, "max_yield_day": 10, "interval": 2, "max_yield": 4, "unfert_max_yield": 4, "ongoing": True, "base_price": 120},
    "MELON": {"seed": 80, "first_yield_day": 10, "max_yield_day": 12, "interval": 0, "max_yield": 6, "unfert_max_yield": 6, "ongoing": False, "base_price": 250},
}

ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP", "first_yield_day": 4, "interval": 1, "max_held": 4, "product": "EGG"},
    "COW": {"cost": 400, "structure": "PASTURE", "first_yield_day": 8, "interval": 2, "max_held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first_yield_day": 6, "interval": 3, "max_held": 6, "product": "WOOL"},
}

PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]

SHOPS = {
    "BAKERY": ["EGG", "WHEAT"],
    "PIZZA_SHOP": ["MILK", "TOMATO", "WHEAT"],
    "BRUNCH_SPOT": ["EGG", "WHEAT", "STRAWBERRY"],
    "YARN_STORE": ["WOOL"],
    "ICE_CREAM_SHOP": ["STRAWBERRY", "MILK", "WHEAT"],
    "PET_CAFE": ["CARROT"],
    "SMOOTHIE_SHOP": ["STRAWBERRY", "MILK"],
    "FARMERS_MARKET": ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY"],
}

SHED_ACCESS_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]

# Balanced 2-Coop + 2-Pasture Layout (Immediately adjacent to shed corners)
COOP_SLOTS = [(3, 4), (4, 3)]
PASTURE_SLOTS = [(3, 3), (2, 3)]
ALL_LIVESTOCK_SLOTS = COOP_SLOTS + PASTURE_SLOTS


class OpponentProfiler:
    def __init__(self):
        self.opp_cows = 0
        self.opp_geese = 0
        self.opp_sheep = 0
        self.is_competitive = False

    def update(self, opp_farm: Dict[str, Any], day: int):
        self.opp_cows = 0
        self.opp_geese = 0
        self.opp_sheep = 0
        tiles = opp_farm.get("tiles", [])

        for row in tiles:
            for t in row:
                if isinstance(t, dict) and "animal" in t:
                    a = t.get("animal")
                    if a == "COW": self.opp_cows += 1
                    elif a == "GOOSE": self.opp_geese += 1
                    elif a == "SHEEP": self.opp_sheep += 1

        total_animals = self.opp_cows + self.opp_geese + self.opp_sheep
        opp_hires = opp_farm.get("hires_today", 0)
        if total_animals > 0 or opp_hires > 0 or opp_farm.get("money", 0) > 3500:
            self.is_competitive = True


class StrategicPlanner:
    def __init__(self):
        self.melons_planted = 0

    def reset(self):
        self.melons_planted = 0

    def compute_crop_npv(self, crop: str, day: int, market_prices: Dict[str, int], market_inv: Dict[str, int]) -> float:
        rem_days = 29 - day
        c_data = CROPS[crop]
        first_yield = c_data["first_yield_day"]
        max_yield_day = c_data["max_yield_day"]

        if rem_days < first_yield:
            return -999.0

        if crop == "MELON":
            if day > 0 or self.melons_planted >= 21:
                return -999.0
            cur_price = min(market_prices.get("MELON", 250), 240)
            return ((6 * cur_price) - c_data["seed"]) / 10.0

        if c_data["ongoing"]:
            harvest_days = rem_days - first_yield
            num_harvests = 1 + (harvest_days // max(1, c_data["interval"]))
            cur_price = market_prices.get(crop, c_data["base_price"])
            profit = (num_harvests * cur_price) - c_data["seed"]
            return profit / rem_days if profit > 0 else -999.0
        else:
            if rem_days >= max_yield_day:
                units = c_data["unfert_max_yield"]
                cycle = max_yield_day
            else:
                units = 1
                cycle = first_yield
            cur_price = market_prices.get(crop, c_data["base_price"])
            profit = (units * cur_price) - c_data["seed"]
            return profit / cycle if profit > 0 else -999.0

    def select_best_crop(self, day: int, market_prices: Dict[str, int], market_inv: Dict[str, int], unlocked_shops: List[str]) -> Optional[str]:
        if day == 0:
            return "MELON"

        candidates = ["CARROT", "WHEAT"]
        # Check if Strawberry is demanded by unlocked shops on Day 11
        if day == 11 and (29 - day) >= 10:
            berry_shops = sum(1 for s in unlocked_shops if s in ("BRUNCH_SPOT", "ICE_CREAM_SHOP", "SMOOTHIE_SHOP", "FARMERS_MARKET"))
            if berry_shops >= 1:
                candidates.append("STRAWBERRY")

        scored = [
            (self.compute_crop_npv(c, day, market_prices, market_inv), c)
            for c in candidates
        ]
        scored.sort(reverse=True)
        return scored[0][1] if scored[0][0] > 0 else "CARROT"

    def calculate_labor_requirement(self, day: int, unlocked_quadrants: List[str]) -> int:
        if day < 11:
            return 4
        elif len(unlocked_quadrants) > 1:
            # Expanded farm with 50 tiles
            return 4 if day >= 28 else 6
        else:
            return 3 if day >= 28 else 4


class RobustWorkerRouter:
    def __init__(self):
        self.worker_targets: Dict[int, Optional[Tuple[int, int]]] = {}
        self.current_day: int = -1

    def reset(self):
        self.worker_targets.clear()
        self.current_day = -1

    def _reset_if_new_day(self, day: int):
        if day != self.current_day:
            self.current_day = day
            self.worker_targets.clear()

    def get_pending_tasks(
        self,
        tiles: List[List[Any]],
        day: int,
        plant_crop: Optional[str],
        seeds_available: int,
    ) -> List[Tuple[int, int, str, int, Optional[str]]]:
        tasks: List[Tuple[int, int, str, int, Optional[str]]] = []
        seeds_left = seeds_available

        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                tile = tiles[y][x]
                if tile == "LOCKED":
                    continue

                if (x, y) in ALL_LIVESTOCK_SLOTS:
                    if tile is None:
                        struct = "BUILD_COOP" if (x, y) in COOP_SLOTS else "BUILD_PASTURE"
                        tasks.append((x, y, struct, 1, None))
                    continue

                if tile is None:
                    # Extended planting allowed up to Day 27 for fast 2-day Carrots
                    if plant_crop and seeds_left > 0 and day <= 27:
                        tasks.append((x, y, "PLANT", 5, plant_crop))
                        seeds_left -= 1
                    continue

                if isinstance(tile, dict):
                    kind = tile.get("kind")
                    if kind == "WEED":
                        tasks.append((x, y, "DIG", 2, None))
                        continue

                    if kind == "PLANT":
                        crop = tile.get("crop")
                        crop_data = CROPS.get(crop, {})
                        age = day - tile.get("planted_day", 0)
                        yield_units = tile.get("yield_units", 0)

                        # Water melon first if bonus yield available today!
                        if crop == "MELON" and not tile.get("watered_today", False) and age >= 6 and yield_units < 6:
                            tasks.append((x, y, "WATER", 1, None))
                            continue

                        should_harvest = False
                        if crop == "MELON" and age >= 10 and yield_units >= 6:
                            should_harvest = True
                        elif crop == "MELON" and age >= 12 and yield_units > 0:
                            should_harvest = True
                        elif crop_data.get("ongoing", False) and yield_units > 0:
                            should_harvest = True
                        elif not crop_data.get("ongoing", False) and crop != "MELON" and age >= crop_data.get("max_yield_day", 4):
                            should_harvest = True
                        elif day >= 28 and age >= crop_data.get("first_yield_day", 2) and yield_units > 0:
                            should_harvest = True

                        if should_harvest:
                            tasks.append((x, y, "HARVEST", 2, None))
                            continue

                        if not tile.get("watered_today", False):
                            unwatered = tile.get("consecutive_unwatered", 0)
                            prio = 1 if unwatered >= 1 else 3
                            tasks.append((x, y, "WATER", prio, None))
                            continue

        tasks.sort(key=lambda t: t[3])
        return tasks

    def plan_unit_actions(
        self,
        farmer_pos: List[int],
        hands_pos: List[List[int]],
        tiles: List[List[Any]],
        day: int,
        hour: int,
        plant_crop: Optional[str],
        seeds: Dict[str, int],
        shed: Dict[str, int],
        inventories: List[Dict[str, int]],
        planner: StrategicPlanner,
    ) -> Tuple[List[str], List[List[str]]]:
        self._reset_if_new_day(day)

        num_hands = len(hands_pos)
        total_workers = 1 + num_hands
        all_positions = [farmer_pos] + hands_pos
        actions: List[List[str]] = [["PASS"] for _ in range(total_workers)]

        # 1. FARMER DEDICATED LIVESTOCK HUB
        farmer_inv = inventories[0] if len(inventories) > 0 else {}
        farmer_p = (farmer_pos[0], farmer_pos[1])
        farmer_acted = False

        if farmer_p in SHED_ACCESS_TILES:
            for animal, struct in [("COW", "PASTURE"), ("SHEEP", "PASTURE"), ("GOOSE", "COOP")]:
                if shed.get(animal, 0) > 0 and farmer_inv.get(animal, 0) == 0:
                    slots = COOP_SLOTS if struct == "COOP" else PASTURE_SLOTS
                    has_empty = any(
                        isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == struct and "animal" not in tiles[cy][cx]
                        for cx, cy in slots
                    )
                    if has_empty:
                        actions[0] = ["PICKUP", animal, 1]
                        farmer_acted = True
                        break

            if not farmer_acted:
                animals_on_board = sum(
                    1 for cx, cy in ALL_LIVESTOCK_SLOTS
                    if isinstance(tiles[cy][cx], dict) and "animal" in tiles[cy][cx]
                )
                if animals_on_board > 0 and farmer_inv.get("WHEAT", 0) < animals_on_board and shed.get("WHEAT", 0) > 0:
                    needed = animals_on_board - farmer_inv.get("WHEAT", 0)
                    take = min(needed, shed.get("WHEAT", 0))
                    if take > 0:
                        actions[0] = ["PICKUP", "WHEAT", take]
                        farmer_acted = True

        if not farmer_acted and farmer_p in ALL_LIVESTOCK_SLOTS:
            cx, cy = farmer_p
            c_tile = tiles[cy][cx]

            if c_tile is None:
                struct_cmd = "BUILD_COOP" if (cx, cy) in COOP_SLOTS else "BUILD_PASTURE"
                actions[0] = [struct_cmd]
                farmer_acted = True
            elif isinstance(c_tile, dict) and c_tile.get("kind") in ("COOP", "PASTURE"):
                if "animal" not in c_tile:
                    for animal in ["COW", "SHEEP", "GOOSE"]:
                        if farmer_inv.get(animal, 0) > 0 and ANIMALS[animal]["structure"] == c_tile["kind"]:
                            actions[0] = ["PLACE", animal]
                            farmer_acted = True
                            break
                else:
                    if not c_tile.get("fed_today", False) and farmer_inv.get("WHEAT", 0) > 0:
                        actions[0] = ["FEED"]
                        farmer_acted = True
                    elif not c_tile.get("cared_today", False):
                        actions[0] = ["CARE"]
                        farmer_acted = True
                    elif c_tile.get("yield_units", 0) > 0:
                        actions[0] = ["HARVEST"]
                        farmer_acted = True
                    elif c_tile.get("fertilizer_available", False):
                        actions[0] = ["COLLECT_FERTILIZER"]
                        farmer_acted = True

        if not farmer_acted:
            target_hub_slot = None
            for cx, cy in ALL_LIVESTOCK_SLOTS:
                ct = tiles[cy][cx]
                if ct is None:
                    target_hub_slot = (cx, cy)
                    break
                if isinstance(ct, dict) and ct.get("kind") in ("COOP", "PASTURE"):
                    if "animal" not in ct:
                        for an in ["COW", "SHEEP", "GOOSE"]:
                            if ANIMALS[an]["structure"] == ct["kind"] and (farmer_inv.get(an, 0) > 0 or shed.get(an, 0) > 0):
                                target_hub_slot = (cx, cy)
                                break
                        if target_hub_slot:
                            break
                    else:
                        needs_feed = not ct.get("fed_today", False) and (farmer_inv.get("WHEAT", 0) > 0 or shed.get("WHEAT", 0) > 0)
                        needs_care = not ct.get("cared_today", False)
                        has_yield = ct.get("yield_units", 0) > 0
                        has_fert = ct.get("fertilizer_available", False)
                        if needs_feed or needs_care or has_yield or has_fert:
                            target_hub_slot = (cx, cy)
                            break

            if target_hub_slot is not None:
                needs_shed = False
                ct = tiles[target_hub_slot[1]][target_hub_slot[0]]
                if isinstance(ct, dict) and ct.get("kind") in ("COOP", "PASTURE"):
                    if "animal" not in ct:
                        for an in ["COW", "SHEEP", "GOOSE"]:
                            if ANIMALS[an]["structure"] == ct["kind"] and farmer_inv.get(an, 0) == 0 and shed.get(an, 0) > 0:
                                needs_shed = True
                                break
                    elif "animal" in ct and not ct.get("fed_today", False) and farmer_inv.get("WHEAT", 0) == 0 and shed.get("WHEAT", 0) > 0:
                        needs_shed = True

                nav_target = (4, 4) if needs_shed else target_hub_slot
                dx = nav_target[0] - farmer_pos[0]
                dy = nav_target[1] - farmer_pos[1]
                if dx > 0: actions[0] = ["EAST"]
                elif dx < 0: actions[0] = ["WEST"]
                elif dy > 0: actions[0] = ["SOUTH"]
                elif dy < 0: actions[0] = ["NORTH"]
                farmer_acted = True

        # 2. FIELD TASKS DISPATCH WITH HYSTERESIS & PERSISTENCE
        seeds_available = seeds.get(plant_crop, 0) if plant_crop else 0
        pending_tasks = self.get_pending_tasks(tiles, day, plant_crop, seeds_available)
        task_map: Dict[Tuple[int, int], Tuple[str, Optional[str]]] = {
            (t[0], t[1]): (t[2], t[4]) for t in pending_tasks
        }
        claimed_targets: Set[Tuple[int, int]] = set()

        # Step A: Perform immediate action if standing on pending task
        for w_idx, pos in enumerate(all_positions):
            if actions[w_idx] != ["PASS"]:
                continue
            p_tuple = (pos[0], pos[1])
            if p_tuple in task_map:
                act, arg = task_map[p_tuple]
                if act == "PLANT":
                    actions[w_idx] = ["PLANT", arg]
                    if arg == "MELON":
                        planner.melons_planted += 1
                elif act in ("BUILD_COOP", "BUILD_PASTURE"):
                    actions[w_idx] = [act]
                else:
                    actions[w_idx] = [act]

                del task_map[p_tuple]
                self.worker_targets[w_idx] = None
                claimed_targets.add(p_tuple)

        # Step B: Route towards targets with persistent commitment
        for w_idx, pos in enumerate(all_positions):
            if actions[w_idx] != ["PASS"]:
                continue

            cur_pos = (pos[0], pos[1])
            target = self.worker_targets.get(w_idx)

            if target is not None and target in task_map:
                claimed_targets.add(target)
            else:
                best_target = None
                best_dist = 999999
                for (tx, ty) in task_map.keys():
                    if (tx, ty) in claimed_targets:
                        continue
                    dist = abs(cur_pos[0] - tx) + abs(cur_pos[1] - ty)
                    if dist < best_dist:
                        best_dist = dist
                        best_target = (tx, ty)

                target = best_target
                self.worker_targets[w_idx] = target
                if target is not None:
                    claimed_targets.add(target)

            if target is not None:
                dx = target[0] - cur_pos[0]
                dy = target[1] - cur_pos[1]
                if dx > 0: actions[w_idx] = ["EAST"]
                elif dx < 0: actions[w_idx] = ["WEST"]
                elif dy > 0: actions[w_idx] = ["SOUTH"]
                elif dy < 0: actions[w_idx] = ["NORTH"]
            else:
                shed_dists = [(abs(cur_pos[0] - sx) + abs(cur_pos[1] - sy), (sx, sy)) for (sx, sy) in SHED_ACCESS_TILES]
                shed_dists.sort()
                sx, sy = shed_dists[0][1]
                dx = sx - cur_pos[0]
                dy = sy - cur_pos[1]
                if dx > 0: actions[w_idx] = ["EAST"]
                elif dx < 0: actions[w_idx] = ["WEST"]
                elif dy > 0: actions[w_idx] = ["SOUTH"]
                elif dy < 0: actions[w_idx] = ["NORTH"]
                else: actions[w_idx] = ["PASS"]

        return actions[0], actions[1:]


class MasterMarketManager:
    def generate_market_orders(
        self,
        day: int,
        hour: int,
        money: float,
        hires_today: int,
        target_hands: int,
        crop_to_buy: Optional[str],
        seeds: Dict[str, int],
        shed: Dict[str, int],
        market_prices: Dict[str, int],
        tiles: List[List[Any]],
        unlocked_quadrants: List[str],
        profiler: OpponentProfiler,
        inventories: Optional[List[Dict[str, int]]] = None,
    ) -> List[List[Any]]:
        orders: List[List[Any]] = []
        simulated_money = money

        if inventories is None:
            inventories = [{}]

        # 1. HIRE farm hands at start of day
        if hires_today < target_hands and hour <= 2:
            hands_to_hire = target_hands - hires_today
            for _ in range(min(hands_to_hire, 5)):
                orders.append(["HIRE"])
                if len(orders) >= 10:
                    return orders

        # 2. MID-GAME LAND EXPANSION (Day 11, funded by Melon harvest)
        if day == 11 and hour <= 2 and "NE" not in unlocked_quadrants and simulated_money >= 12000:
            orders.append(["BUY_LAND"])
            simulated_money -= 1000
            if len(orders) >= 10:
                return orders

        # 3. PROACTIVE WHEAT FEED PURCHASE
        wheat_in_shed = shed.get("WHEAT", 0)
        animals_on_board = sum(
            1 for cx, cy in ALL_LIVESTOCK_SLOTS
            if isinstance(tiles[cy][cx], dict) and "animal" in tiles[cy][cx]
        )
        if day < 28 and wheat_in_shed < max(8, animals_on_board * 2) and simulated_money >= 350:
            buy_qty = max(8, animals_on_board * 3) - wheat_in_shed
            orders.append(["BUY_PRODUCT", "WHEAT", buy_qty])
            simulated_money -= buy_qty * 25
            if len(orders) >= 10:
                return orders

        # 4. BALANCED LIVESTOCK PURCHASES (2 Geese + 2 Cows)
        empty_coops = sum(1 for cx, cy in COOP_SLOTS if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "COOP" and "animal" not in tiles[cy][cx])
        empty_pastures = sum(1 for cx, cy in PASTURE_SLOTS if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "PASTURE" and "animal" not in tiles[cy][cx])

        geese_owned = sum(1 for cx, cy in COOP_SLOTS if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("animal") == "GOOSE") + shed.get("GOOSE", 0) + sum(inv.get("GOOSE", 0) for inv in inventories)
        if empty_coops > 0 and geese_owned < len(COOP_SLOTS) and day <= 8 and simulated_money >= 450:
            orders.append(["BUY_ANIMAL", "GOOSE", 1])
            simulated_money -= 300
            if len(orders) >= 10:
                return orders

        pasture_animals_owned = sum(
            1 for cx, cy in PASTURE_SLOTS
            if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("animal") in ("COW", "SHEEP")
        ) + shed.get("COW", 0) + shed.get("SHEEP", 0) + sum(inv.get("COW", 0) + inv.get("SHEEP", 0) for inv in inventories)

        if empty_pastures > 0 and pasture_animals_owned < len(PASTURE_SLOTS) and day <= 13 and simulated_money >= 550:
            cost = ANIMALS["COW"]["cost"]
            orders.append(["BUY_ANIMAL", "COW", 1])
            simulated_money -= cost
            if len(orders) >= 10:
                return orders

        # 5. BUY_SEED (ONLY CROP TILES, EXTENDED UP TO DAY 27)
        empty_crop_tiles = sum(
            1 for y in range(BOARD_SIZE) for x in range(BOARD_SIZE)
            if tiles[y][x] is None and (x, y) not in ALL_LIVESTOCK_SLOTS and tiles[y][x] != "LOCKED"
        )
        if crop_to_buy and empty_crop_tiles > 0 and day <= 27:
            current_seed_count = sum(seeds.values())
            needed_seeds = empty_crop_tiles - current_seed_count
            if needed_seeds > 0:
                seed_cost = CROPS[crop_to_buy]["seed"]
                available_cash = max(0.0, simulated_money - 300.0)
                can_afford = int(available_cash // seed_cost)
                buy_qty = min(needed_seeds, can_afford, 25)
                if buy_qty > 0:
                    orders.append(["BUY_SEED", crop_to_buy, buy_qty])
                    simulated_money -= buy_qty * seed_cost
                    if len(orders) >= 10:
                        return orders

        # 6. SELL PRODUCE (Fast liquidation to keep shed empty & cash liquid)
        is_liquidation_phase = (day >= 28)
        shed_total = sum(v for k, v in shed.items() if k in PRODUCTS)

        for product in PRODUCTS:
            qty = shed.get(product, 0)
            if qty <= 0:
                continue

            current_p = market_prices.get(product, 25)
            should_sell = False

            if is_liquidation_phase:
                should_sell = True
            elif shed_total >= 35:
                should_sell = True
            elif product in ("MILK", "WOOL", "EGG", "FERTILIZER"):
                should_sell = True
            elif product == "MELON" and current_p >= 150:
                should_sell = True
            elif product in ("CARROT", "STRAWBERRY", "TOMATO") and current_p >= 25:
                should_sell = True
            elif product == "WHEAT" and current_p >= 18:
                if animals_on_board > 0 and qty <= (animals_on_board * 2):
                    should_sell = False
                else:
                    should_sell = True

            if should_sell:
                orders.append(["SELL", product, qty])
                if len(orders) >= 10:
                    break

        return orders[:10]


PROFILER = OpponentProfiler()
PLANNER = StrategicPlanner()
ROUTER = RobustWorkerRouter()
MARKET_MGR = MasterMarketManager()


def agent(obs: Dict[str, Any]) -> Dict[str, Any]:
    player = obs["player"]
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)

    if day == 0 and hour == 0:
        PLANNER.reset()
        ROUTER.reset()

    me = obs["farms"][player]
    opp_farm = obs["farms"][1 - player]
    private = obs["private"]

    money = me["money"]
    tiles = me["tiles"]
    farmer_pos = me["farmer"]
    hands_pos = me.get("hands", [])
    hires_today = me.get("hires_today", 0)
    unlocked_quadrants = me.get("unlocked_quadrants", ["NW"])

    shed = private.get("shed", {})
    seeds = private.get("seeds", {})
    inventories = private.get("inventories", [{}])

    market = obs.get("market", {})
    market_prices = market.get("prices", {})
    market_inv = market.get("inventory", {})
    town = obs.get("town", {})
    unlocked_shops = town.get("unlocked_shops", [])

    # 1. Profile Opponent
    PROFILER.update(opp_farm, day)

    # 2. Dynamic Agro Strategy
    best_crop = PLANNER.select_best_crop(day, market_prices, market_inv, unlocked_shops)

    plant_crop = None
    for s_crop, s_qty in seeds.items():
        if s_qty > 0 and PLANNER.compute_crop_npv(s_crop, day, market_prices, market_inv) > 0:
            plant_crop = s_crop
            break
    if plant_crop is None:
        plant_crop = best_crop

    target_hands = PLANNER.calculate_labor_requirement(day, unlocked_quadrants)

    # 3. Market Orders Execution
    market_orders = MARKET_MGR.generate_market_orders(
        day=day,
        hour=hour,
        money=money,
        hires_today=hires_today,
        target_hands=target_hands,
        crop_to_buy=best_crop,
        seeds=seeds,
        shed=shed,
        market_prices=market_prices,
        tiles=tiles,
        unlocked_quadrants=unlocked_quadrants,
        profiler=PROFILER,
        inventories=inventories,
    )

    # 4. Multi-Unit Persistent Spatial Routing
    farmer_action, hands_actions = ROUTER.plan_unit_actions(
        farmer_pos=farmer_pos,
        hands_pos=hands_pos,
        tiles=tiles,
        day=day,
        hour=hour,
        plant_crop=plant_crop,
        seeds=seeds,
        shed=shed,
        inventories=inventories,
        planner=PLANNER,
    )

    return {
        "farmer": farmer_action,
        "hands": hands_actions,
        "market": market_orders,
    }

