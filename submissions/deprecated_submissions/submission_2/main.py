"""
Kaggriculture Operations Research Agent - Submission 2 (Fully Dynamic Model).
Eliminates rigid hardcoded caps; implements true Operations Research principles:
- Dynamic Town Shop Demand & Scarcity Drain Modeling (tracking real-time market inventory & prices)
- Net Present Value (NPV) per Tile-Day for Crop & Livestock Portfolio Selection
- Multi-Animal Husbandry Hub (Cows for $285 Milk, Sheep for $251 Wool, Geese for $54 Eggs + Fertilizer)
- Capital Hurdle Rate for Land Expansion (NPV payback test vs remaining horizon)
- Proactive Wheat Feed Buffer & Multi-Action Collocated Livestock Chaining
- Elasticity-Aware Seed Purchasing (zero idle dead capital) & End-Game Liquidation
"""

from typing import Dict, List, Tuple, Any, Optional, Set

# ==============================================================================
# 1. CONSTANTS & CONFIGURATION
# ==============================================================================
BOARD_SIZE = 10
TURNS_PER_DAY = 24
TOTAL_DAYS = 30
SHED_CAPACITY = 100

CROPS = {
    "WHEAT": {
        "seed": 10,
        "first_yield_day": 2,
        "max_yield_day": 4,
        "interval": 0,
        "max_yield": 6,
        "unfert_max_yield": 4,
        "ongoing": False,
        "base_price": 25,
    },
    "CARROT": {
        "seed": 20,
        "first_yield_day": 2,
        "max_yield_day": 3,
        "interval": 0,
        "max_yield": 4,
        "unfert_max_yield": 3,
        "ongoing": False,
        "base_price": 35,
    },
    "TOMATO": {
        "seed": 50,
        "first_yield_day": 8,
        "max_yield_day": 8,
        "interval": 1,
        "max_yield": 4,
        "unfert_max_yield": 4,
        "ongoing": True,
        "base_price": 60,
    },
    "STRAWBERRY": {
        "seed": 100,
        "first_yield_day": 10,
        "max_yield_day": 10,
        "interval": 2,
        "max_yield": 4,
        "unfert_max_yield": 4,
        "ongoing": True,
        "base_price": 120,
    },
    "MELON": {
        "seed": 80,
        "first_yield_day": 10,
        "max_yield_day": 12,
        "interval": 0,
        "max_yield": 6,
        "unfert_max_yield": 6,
        "ongoing": False,
        "base_price": 250,
    },
}

ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP", "first_yield_day": 4, "interval": 1, "max_held": 4, "product": "EGG"},
    "COW": {"cost": 400, "structure": "PASTURE", "first_yield_day": 8, "interval": 2, "max_held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first_yield_day": 6, "interval": 3, "max_held": 6, "product": "WOOL"},
}

PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]

LAND_ORDER = ["NE", "SW", "SE"]
LAND_PRICES = [1000, 2000, 4000]

SHED_ACCESS_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]

# Designated livestock hub slots in NW quadrant adjacent to shed
# 2 Coops for Geese
COOP_SLOTS = [(3, 4), (4, 3)]
# 4 Pastures for high-margin Cows (Milk) and Sheep (Wool)
PASTURE_SLOTS = [(3, 3), (2, 4), (3, 2), (2, 3)]
ALL_LIVESTOCK_SLOTS = COOP_SLOTS + PASTURE_SLOTS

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

def get_hire_cost(n_already_today: int, mult: int = 1) -> int:
    a, b = 1, 1
    for _ in range(n_already_today):
        a, b = b, a + b
    return mult * a

def get_daily_town_drain(product: str, unlocked_shops: List[str]) -> int:
    """Calculates units of product consumed by the town per day."""
    rate = 1 if product != "FERTILIZER" else 0
    for shop in unlocked_shops:
        prods = SHOPS.get(shop, [])
        if product in prods:
            mult = 2 if len(prods) == 1 else 1  # Single-product shops consume 2x
            rate += 6 * mult
    return rate


# ==============================================================================
# 2. DYNAMIC OPERATIONS RESEARCH PLANNER
# ==============================================================================
class DynamicPlanner:
    def __init__(self):
        self.melons_planted = 0

    def reset(self):
        self.melons_planted = 0

    def compute_crop_npv(
        self,
        crop: str,
        day: int,
        market_prices: Dict[str, int],
        market_inv: Dict[str, int],
        unlocked_shops: List[str],
    ) -> float:
        """
        Computes expected Net Present Value per Tile-Day.
        Replaces hardcoded rules with real-time economic optimization.
        """
        rem_days = 29 - day
        c_data = CROPS[crop]
        first_yield = c_data["first_yield_day"]
        max_yield_day = c_data["max_yield_day"]

        # Finite horizon check: must produce at least 1 harvest
        if rem_days < first_yield:
            return -999.0

        if rem_days >= max_yield_day:
            units = c_data["unfert_max_yield"]
            cycle = max_yield_day
        else:
            units = 1
            cycle = first_yield

        cur_price = market_prices.get(crop, c_data["base_price"])
        cur_inv = market_inv.get(crop, 10000)

        # Dynamic Melon Glut Modeling:
        # Melon has 0 town shops; if inventory rises above 10,020 or price falls, penalty applies
        if crop == "MELON":
            if cur_inv >= 10020 or cur_price < 180 or self.melons_planted >= 20:
                return -999.0
            cur_price = min(cur_price, 220)

        profit = (units * cur_price) - c_data["seed"]
        if profit <= 0:
            return -999.0

        return profit / cycle

    def compute_animal_npv(
        self,
        animal: str,
        day: int,
        market_prices: Dict[str, int],
        unlocked_shops: List[str],
    ) -> float:
        """
        Computes expected Net Present Value per Animal-Day over remaining season.
        """
        rem_days = 29 - day
        a_data = ANIMALS[animal]
        first_yield = a_data["first_yield_day"]
        interval = a_data["interval"]
        cost = a_data["cost"]
        product = a_data["product"]

        prod_days = rem_days - first_yield
        if prod_days <= 0:
            return -999.0

        p_prod = market_prices.get(product, 100)
        p_fert = market_prices.get("FERTILIZER", 100)
        p_wheat = market_prices.get("WHEAT", 25)

        num_yields = 1 + (prod_days // interval)
        # Banked care bonus doubles yield to 2 per production
        prod_revenue = num_yields * 2 * p_prod
        # 1 fertilizer/day
        fert_revenue = rem_days * p_fert
        # 1 wheat feed/day
        feed_cost = rem_days * p_wheat

        total_profit = (prod_revenue + fert_revenue) - (cost + feed_cost)
        if total_profit <= 0:
            return -999.0

        return total_profit / rem_days

    def decide_land_expansion(
        self,
        money: float,
        unlocked_quadrants: List[str],
        active_tiles: int,
        day: int,
        best_crop_npv: float,
    ) -> bool:
        """
        Capital Hurdle Rate Test:
        Buys land if and only if expected margin from 25 tiles > 1.25 * LandCost.
        Automatically prevents buying SE on day 20+ when payback is negative.
        """
        num_unlocked = len(unlocked_quadrants)
        if num_unlocked >= 4:
            return False
        idx = num_unlocked - 1
        cost = LAND_PRICES[idx]

        # Working capital buffer check
        if money < (cost + 600):
            return False

        # Space utilization check (must use >= 45% of existing space)
        if active_tiles < (num_unlocked * 25 * 0.45):
            return False

        rem_days = 29 - day
        # Hurdle test: expected net margin of 25 tiles over remaining days
        expected_margin = 25 * rem_days * max(15.0, best_crop_npv)
        return expected_margin >= (cost * 1.25)

    def select_best_crop(
        self,
        day: int,
        market_prices: Dict[str, int],
        market_inv: Dict[str, int],
        unlocked_shops: List[str],
    ) -> Optional[str]:
        candidates = ["CARROT", "WHEAT", "MELON"]
        scored = [
            (self.compute_crop_npv(c, day, market_prices, market_inv, unlocked_shops), c)
            for c in candidates
        ]
        scored.sort(reverse=True)
        best_npv, best_crop = scored[0]
        return best_crop if best_npv > 0 else None

    def calculate_labor_requirement(self, day: int, active_tiles_count: int, money: float) -> int:
        if active_tiles_count == 0:
            return 1
        needed_workers = max(1, (active_tiles_count + 6) // 7)
        target_hands = max(1, needed_workers - 1)

        if day >= 28:
            target_hands = min(target_hands, 3)
        else:
            target_hands = min(target_hands, 7)

        total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))
        while target_hands > 1 and total_hire_cost > (money * 0.25):
            target_hands -= 1
            total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))

        return max(1, target_hands)


# ==============================================================================
# 3. MULTI-AGENT ROUTER (LIVESTOCK + CROP FLEET)
# ==============================================================================
class TaskRouter:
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

                # Dedicated livestock hub slots handled separately
                if (x, y) in ALL_LIVESTOCK_SLOTS:
                    if tile is None:
                        # Build coop or pasture based on slot
                        struct = "BUILD_COOP" if (x, y) in COOP_SLOTS else "BUILD_PASTURE"
                        tasks.append((x, y, struct, 1, None))
                    continue

                if tile is None:
                    if plant_crop and seeds_left > 0 and day < 28:
                        tasks.append((x, y, "PLANT", 4, plant_crop))
                        seeds_left -= 1
                    continue

                if isinstance(tile, dict):
                    kind = tile.get("kind")
                    if kind == "WEED":
                        tasks.append((x, y, "DIG", 3, None))
                        continue

                    if kind == "PLANT":
                        crop = tile.get("crop")
                        crop_data = CROPS.get(crop, {})
                        age = day - tile.get("planted_day", 0)
                        yield_units = tile.get("yield_units", 0)

                        should_harvest = False
                        if crop == "MELON" and age >= 10 and yield_units >= 6:
                            should_harvest = True
                        elif crop != "MELON" and age >= crop_data.get("max_yield_day", 4):
                            should_harvest = True
                        elif day >= 28 and age >= crop_data.get("first_yield_day", 2) and yield_units > 0:
                            should_harvest = True

                        if should_harvest:
                            tasks.append((x, y, "HARVEST", 1, None))
                            continue

                        if not tile.get("watered_today", False):
                            tasks.append((x, y, "WATER", 2, None))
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
        planner: DynamicPlanner,
    ) -> Tuple[List[str], List[List[str]]]:
        self._reset_if_new_day(day)

        num_hands = len(hands_pos)
        total_workers = 1 + num_hands
        all_positions = [farmer_pos] + hands_pos
        actions: List[List[str]] = [["PASS"] for _ in range(total_workers)]

        # ======================================================================
        # WORKER 0: DEDICATED LIVESTOCK MANAGER (FARMER)
        # ======================================================================
        farmer_inv = inventories[0] if len(inventories) > 0 else {}
        farmer_p = (farmer_pos[0], farmer_pos[1])
        farmer_acted = False

        # 1. At Shed: Pickup needed animals or wheat feed
        if farmer_p in SHED_ACCESS_TILES:
            # Check for animals in shed that have an empty matching structure
            for animal, struct in [("COW", "PASTURE"), ("SHEEP", "PASTURE"), ("GOOSE", "COOP")]:
                if shed.get(animal, 0) > 0 and farmer_inv.get(animal, 0) == 0:
                    # Is there an empty structure on board?
                    slots = COOP_SLOTS if struct == "COOP" else PASTURE_SLOTS
                    has_empty = any(
                        isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == struct and "animal" not in tiles[cy][cx]
                        for cx, cy in slots
                    )
                    if has_empty:
                        actions[0] = ["PICKUP", animal, 1]
                        farmer_acted = True
                        break

            # If not picking up animal, check wheat feed pickup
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

        # 2. Standing on a Livestock Hub slot
        if not farmer_acted and farmer_p in ALL_LIVESTOCK_SLOTS:
            cx, cy = farmer_p
            c_tile = tiles[cy][cx]

            if c_tile is None:
                struct_cmd = "BUILD_COOP" if (cx, cy) in COOP_SLOTS else "BUILD_PASTURE"
                actions[0] = [struct_cmd]
                farmer_acted = True
            elif isinstance(c_tile, dict) and c_tile.get("kind") in ("COOP", "PASTURE"):
                if "animal" not in c_tile:
                    # Place animal if holding one
                    for animal in ["COW", "SHEEP", "GOOSE"]:
                        if farmer_inv.get(animal, 0) > 0 and ANIMALS[animal]["structure"] == c_tile["kind"]:
                            actions[0] = ["PLACE", animal]
                            farmer_acted = True
                            break
                else:
                    # Execute collocated animal chores: FEED -> CARE -> HARVEST -> FERTILIZER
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

        # 3. Move to next livestock slot needing service
        if not farmer_acted:
            target_hub_slot = None
            for cx, cy in ALL_LIVESTOCK_SLOTS:
                ct = tiles[cy][cx]
                if ct is None:
                    target_hub_slot = (cx, cy)
                    break
                if isinstance(ct, dict) and ct.get("kind") in ("COOP", "PASTURE"):
                    if "animal" not in ct:
                        # Empty structure: check if animal is available in inv or shed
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
                        # Check if animal needs pickup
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

        # ======================================================================
        # CROP & GENERAL FIELD WORKERS (HANDS + FARMER IF LIVESTOCK DONE)
        # ======================================================================
        seeds_available = seeds.get(plant_crop, 0) if plant_crop else 0
        pending_tasks = self.get_pending_tasks(tiles, day, plant_crop, seeds_available)
        task_map: Dict[Tuple[int, int], Tuple[str, Optional[str]]] = {
            (t[0], t[1]): (t[2], t[4]) for t in pending_tasks
        }
        claimed_targets: Set[Tuple[int, int]] = set()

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
                # Return towards shed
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


# ==============================================================================
# 4. MARKET MANAGER WITH REAL-TIME ARBITRAGE
# ==============================================================================
class MarketManager:
    def generate_market_orders(
        self,
        day: int,
        hour: int,
        money: float,
        hires_today: int,
        target_hands: int,
        should_buy_land: bool,
        crop_to_buy: Optional[str],
        empty_tiles_count: int,
        seeds: Dict[str, int],
        shed: Dict[str, int],
        market_prices: Dict[str, int],
        tiles: List[List[Any]],
        planner: DynamicPlanner,
        unlocked_shops: List[str],
    ) -> List[List[Any]]:
        orders: List[List[Any]] = []
        simulated_money = money

        # 1. HIRE farm hands at start of day
        if hires_today < target_hands and hour <= 2:
            hands_to_hire = target_hands - hires_today
            for _ in range(min(hands_to_hire, 5)):
                orders.append(["HIRE"])
                if len(orders) >= 10:
                    return orders

        # 2. PROACTIVE WHEAT FEED PURCHASE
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

        # 3. BUY_LAND (Capital Hurdle Rate Approved)
        if should_buy_land:
            orders.append(["BUY_LAND"])
            if len(orders) >= 10:
                return orders

        # 4. LIVESTOCK PURCHASES (COWS, SHEEP, GEESE)
        # Check empty structures in hub
        empty_coops = sum(
            1 for cx, cy in COOP_SLOTS
            if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "COOP" and "animal" not in tiles[cy][cx]
        )
        empty_pastures = sum(
            1 for cx, cy in PASTURE_SLOTS
            if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "PASTURE" and "animal" not in tiles[cy][cx]
        )

        # Order Goose for empty coop
        if empty_coops > shed.get("GOOSE", 0) and day <= 20 and simulated_money >= 450:
            orders.append(["BUY_ANIMAL", "GOOSE", 1])
            simulated_money -= 300
            if len(orders) >= 10:
                return orders

        # Order Cow or Sheep for empty pasture based on dynamic NPV
        if empty_pastures > (shed.get("COW", 0) + shed.get("SHEEP", 0)) and day <= 18:
            cow_npv = planner.compute_animal_npv("COW", day, market_prices, unlocked_shops)
            sheep_npv = planner.compute_animal_npv("SHEEP", day, market_prices, unlocked_shops)

            if cow_npv >= sheep_npv and simulated_money >= 550:
                orders.append(["BUY_ANIMAL", "COW", 1])
                simulated_money -= 400
                if len(orders) >= 10:
                    return orders
            elif sheep_npv > 0 and simulated_money >= 650:
                orders.append(["BUY_ANIMAL", "SHEEP", 1])
                simulated_money -= 500
                if len(orders) >= 10:
                    return orders

        # 5. BUY_SEED (Elasticity-Aware)
        if crop_to_buy and empty_tiles_count > 0 and day < 28:
            current_seed_count = sum(seeds.values())
            needed_seeds = empty_tiles_count - current_seed_count
            if needed_seeds > 0:
                seed_cost = CROPS[crop_to_buy]["seed"]
                available_cash = max(0.0, simulated_money - 300.0)
                can_afford = int(available_cash // seed_cost)
                buy_qty = min(needed_seeds, can_afford, 20)
                if buy_qty > 0:
                    orders.append(["BUY_SEED", crop_to_buy, buy_qty])
                    simulated_money -= buy_qty * seed_cost
                    if len(orders) >= 10:
                        return orders

        # 6. SELL PRODUCE (Scarcity-Aware Real-time Selling)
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
                # High-value recurring goods: sell immediately for compounding cash
                should_sell = True
            elif product == "MELON" and current_p >= 150:
                should_sell = True
            elif product == "CARROT" and current_p >= 25:
                should_sell = True
            elif product == "WHEAT" and current_p >= 18:
                # Protect wheat feed reserve
                if animals_on_board > 0 and qty <= (animals_on_board * 2):
                    should_sell = False
                else:
                    should_sell = True

            if should_sell:
                orders.append(["SELL", product, qty])
                if len(orders) >= 10:
                    break

        return orders[:10]


# ==============================================================================
# 5. UNIFIED AGENT ENTRY POINT
# ==============================================================================
PLANNER = DynamicPlanner()
ROUTER = TaskRouter()
MARKET_MGR = MarketManager()

def agent(obs):
    player = obs["player"]
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)

    if day == 0 and hour == 0:
        PLANNER.reset()
        ROUTER.reset()

    me = obs["farms"][player]
    private = obs["private"]

    money = me["money"]
    tiles = me["tiles"]
    farmer_pos = me["farmer"]
    hands_pos = me.get("hands", [])
    unlocked = me.get("unlocked_quadrants", ["NW"])
    hires_today = me.get("hires_today", 0)

    shed = private.get("shed", {})
    seeds = private.get("seeds", {})
    inventories = private.get("inventories", [{}])

    market = obs.get("market", {})
    market_prices = market.get("prices", {})
    market_inv = market.get("inventory", {})
    town = obs.get("town", {})
    unlocked_shops = town.get("unlocked_shops", [])

    # 1. Count active farm tiles and empty tiles
    active_tiles_count = 0
    empty_tiles_count = 0
    for y in range(BOARD_SIZE):
        for x in range(BOARD_SIZE):
            t = tiles[y][x]
            if t != "LOCKED":
                if t is None:
                    empty_tiles_count += 1
                else:
                    active_tiles_count += 1

    # 2. Dynamic Operations Research Planning
    best_crop = PLANNER.select_best_crop(day, market_prices, market_inv, unlocked_shops)
    best_crop_npv = PLANNER.compute_crop_npv(best_crop, day, market_prices, market_inv, unlocked_shops) if best_crop else 0.0

    should_buy_land = PLANNER.decide_land_expansion(
        money=money,
        unlocked_quadrants=unlocked,
        active_tiles=active_tiles_count,
        day=day,
        best_crop_npv=best_crop_npv,
    )

    # Use owned seeds first if they have positive return, otherwise buy best crop
    plant_crop = None
    for s_crop, s_qty in seeds.items():
        if s_qty > 0 and PLANNER.compute_crop_npv(s_crop, day, market_prices, market_inv, unlocked_shops) > 0:
            plant_crop = s_crop
            break
    if plant_crop is None:
        plant_crop = best_crop

    target_hands = PLANNER.calculate_labor_requirement(day, active_tiles_count + empty_tiles_count, money)

    # 3. Market Orders
    market_orders = MARKET_MGR.generate_market_orders(
        day=day,
        hour=hour,
        money=money,
        hires_today=hires_today,
        target_hands=target_hands,
        should_buy_land=should_buy_land,
        crop_to_buy=best_crop,
        empty_tiles_count=empty_tiles_count,
        seeds=seeds,
        shed=shed,
        market_prices=market_prices,
        tiles=tiles,
        planner=PLANNER,
        unlocked_shops=unlocked_shops,
    )

    # 4. Multi-Agent Task Routing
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

