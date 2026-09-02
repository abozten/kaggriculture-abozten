"""
Kaggriculture Operations Research Baseline Agent (Full Ruleset).
Integrates:
- Livestock Husbandry Engine (Goose cluster, Proactive feed logistics, Daily Care bonuses, Egg harvests, Fertilizer collection)
- Finite-Horizon Knapsack & Market Glut Control (Melons -> Town-responsive Carrots/Wheat -> Terminal Liquidation)
- Town Shop Demand Forecasting & Price-Aware Arbitrage
- Resource-Constrained Labor Sizing (Fibonacci hand hiring)
- Multi-Agent Routing with Collocated Action Chaining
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
        "ongoing": False,
        "base_price": 25,
    },
    "CARROT": {
        "seed": 20,
        "first_yield_day": 2,
        "max_yield_day": 3,
        "interval": 0,
        "max_yield": 4,
        "ongoing": False,
        "base_price": 35,
    },
    "TOMATO": {
        "seed": 50,
        "first_yield_day": 8,
        "max_yield_day": 8,
        "interval": 1,
        "max_yield": 4,
        "ongoing": True,
        "base_price": 60,
    },
    "STRAWBERRY": {
        "seed": 100,
        "first_yield_day": 10,
        "max_yield_day": 10,
        "interval": 2,
        "max_yield": 4,
        "ongoing": True,
        "base_price": 120,
    },
    "MELON": {
        "seed": 80,
        "first_yield_day": 10,
        "max_yield_day": 12,
        "interval": 0,
        "max_yield": 6,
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

# Designated coop cluster slots adjacent to NW shed entrance
COOP_SLOTS = [(3, 4), (4, 3), (3, 3), (2, 4)]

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


# ==============================================================================
# 2. OPERATIONS RESEARCH MACRO PLANNER
# ==============================================================================
class MacroPlanner:
    def __init__(self):
        self.melons_planted = 0
        self.max_melons = 24

    def reset(self):
        self.melons_planted = 0

    def decide_land_expansion(
        self, money: float, unlocked_quadrants: List[str], active_tiles: int, day: int
    ) -> bool:
        num_unlocked = len(unlocked_quadrants)
        if num_unlocked > len(LAND_ORDER):
            return False
        idx = num_unlocked - 1
        if idx >= len(LAND_PRICES):
            return False
            
        cost = LAND_PRICES[idx]
        safety_buffer = 500
        
        if day > 20:
            return False
            
        current_capacity = num_unlocked * 25
        if active_tiles < (current_capacity * 0.45):
            return False

        return money >= (cost + safety_buffer)

    def select_crop_to_plant_from_inventory(self, day: int, seeds: Dict[str, int]) -> Optional[str]:
        remaining_days = (TOTAL_DAYS - 1) - day
        
        if remaining_days < 3:
            return None
            
        if day <= 17 and seeds.get("MELON", 0) > 0 and self.melons_planted < self.max_melons:
            return "MELON"
            
        if seeds.get("CARROT", 0) > 0:
            return "CARROT"
        if seeds.get("WHEAT", 0) > 0:
            return "WHEAT"
            
        for crop in ["MELON", "CARROT", "WHEAT"]:
            if seeds.get(crop, 0) > 0:
                if remaining_days >= CROPS[crop]["first_yield_day"]:
                    return crop
                    
        return None

    def select_crop_to_buy(self, day: int, money: float, unlocked_shops: List[str]) -> Optional[str]:
        remaining_days = (TOTAL_DAYS - 1) - day
        
        if remaining_days < 3:
            return None
            
        if remaining_days < 4:
            if money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            return None

        # Day 18 to 24: Responsive to town shop demand
        if remaining_days < 10:
            carrot_demand = sum(2 if s == "PET_CAFE" else (1 if "CARROT" in SHOPS.get(s, []) else 0) for s in unlocked_shops)
            wheat_demand = sum(1 if "WHEAT" in SHOPS.get(s, []) else 0 for s in unlocked_shops)
            
            if carrot_demand >= wheat_demand and money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            elif money >= CROPS["WHEAT"]["seed"]:
                return "WHEAT"
            elif money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            return None

        # Early season (Day 0 to 17): High value Melons
        if day <= 17 and self.melons_planted < self.max_melons and money >= (CROPS["MELON"]["seed"] + 300):
            return "MELON"
            
        carrot_demand = sum(2 if s == "PET_CAFE" else (1 if "CARROT" in SHOPS.get(s, []) else 0) for s in unlocked_shops)
        if carrot_demand > 0 and money >= CROPS["CARROT"]["seed"]:
            return "CARROT"
        elif money >= CROPS["WHEAT"]["seed"]:
            return "WHEAT"
        elif money >= CROPS["CARROT"]["seed"]:
            return "CARROT"
        return None

    def calculate_labor_requirement(self, day: int, active_tiles_count: int, money: float) -> int:
        if active_tiles_count == 0:
            return 1
        needed_workers = max(1, (active_tiles_count + 6) // 7)
        target_hands = max(1, needed_workers - 1)
        
        if day >= 28:
            target_hands = min(target_hands, 2)
        else:
            target_hands = min(target_hands, 6)
            
        total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))
        while target_hands > 1 and total_hire_cost > (money * 0.25):
            target_hands -= 1
            total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))
            
        return max(1, target_hands)


# ==============================================================================
# 3. MULTI-AGENT TASK ROUTER WITH LIVESTOCK CHORES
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
        plantable_seeds: int,
    ) -> List[Tuple[int, int, str, int, Optional[str]]]:
        tasks: List[Tuple[int, int, str, int, Optional[str]]] = []
        seeds_left = plantable_seeds

        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                tile = tiles[y][x]
                if tile == "LOCKED":
                    continue

                if (x, y) in COOP_SLOTS:
                    if tile is None:
                        tasks.append((x, y, "BUILD_COOP", 1, None))
                    continue

                if tile is None:
                    if plant_crop and seeds_left > 0 and day < 27:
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
                        ongoing = crop_data.get("ongoing", False)

                        should_harvest = False
                        if not ongoing:
                            if crop == "MELON" and age >= 10 and yield_units >= 6:
                                should_harvest = True
                            elif crop != "MELON" and age >= crop_data.get("max_yield_day", 4):
                                should_harvest = True
                            elif day >= 28 and age >= crop_data.get("first_yield_day", 2) and yield_units > 0:
                                should_harvest = True
                        else:
                            if age >= crop_data.get("first_yield_day", 8) and yield_units > 0:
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
        macro_planner: MacroPlanner,
    ) -> Tuple[List[str], List[List[str]]]:
        self._reset_if_new_day(day)
        
        num_hands = len(hands_pos)
        total_workers = 1 + num_hands
        all_positions = [farmer_pos] + hands_pos

        actions: List[List[str]] = [["PASS"] for _ in range(total_workers)]

        # ======================================================================
        # WORKER 0: DEDICATED LIVESTOCK CARE (FARMER)
        # ======================================================================
        farmer_inv = inventories[0] if len(inventories) > 0 else {}
        farmer_p = (farmer_pos[0], farmer_pos[1])
        farmer_handled_livestock = False

        # 1. At shed: check for PICKUP needs
        if farmer_p in SHED_ACCESS_TILES:
            empty_coops = [
                (cx, cy) for (cx, cy) in COOP_SLOTS
                if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "COOP" and "animal" not in tiles[cy][cx]
            ]
            if empty_coops and shed.get("GOOSE", 0) > 0 and farmer_inv.get("GOOSE", 0) == 0:
                actions[0] = ["PICKUP", "GOOSE", 1]
                farmer_handled_livestock = True

            if not farmer_handled_livestock:
                geese_count = sum(
                    1 for (cx, cy) in COOP_SLOTS
                    if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("animal") == "GOOSE"
                )
                if geese_count > 0 and farmer_inv.get("WHEAT", 0) < geese_count and shed.get("WHEAT", 0) > 0:
                    needed_wheat = geese_count - farmer_inv.get("WHEAT", 0)
                    take_wheat = min(needed_wheat, shed.get("WHEAT", 0))
                    if take_wheat > 0:
                        actions[0] = ["PICKUP", "WHEAT", take_wheat]
                        farmer_handled_livestock = True

        # 2. On coop slot
        if not farmer_handled_livestock and farmer_p in COOP_SLOTS:
            cx, cy = farmer_p
            c_tile = tiles[cy][cx]

            if c_tile is None:
                actions[0] = ["BUILD_COOP"]
                farmer_handled_livestock = True
            elif isinstance(c_tile, dict) and c_tile.get("kind") == "COOP":
                if "animal" not in c_tile:
                    if farmer_inv.get("GOOSE", 0) > 0:
                        actions[0] = ["PLACE", "GOOSE"]
                        farmer_handled_livestock = True
                else:
                    if not c_tile.get("fed_today", False) and farmer_inv.get("WHEAT", 0) > 0:
                        actions[0] = ["FEED"]
                        farmer_handled_livestock = True
                    elif not c_tile.get("cared_today", False):
                        actions[0] = ["CARE"]
                        farmer_handled_livestock = True
                    elif c_tile.get("yield_units", 0) > 0:
                        actions[0] = ["HARVEST"]
                        farmer_handled_livestock = True
                    elif c_tile.get("fertilizer_available", False):
                        actions[0] = ["COLLECT_FERTILIZER"]
                        farmer_handled_livestock = True

        # 3. Move to next coop
        if not farmer_handled_livestock:
            target_coop = None
            for (cx, cy) in COOP_SLOTS:
                ct = tiles[cy][cx]
                if ct is None:
                    target_coop = (cx, cy)
                    break
                if isinstance(ct, dict) and ct.get("kind") == "COOP":
                    if "animal" not in ct and (farmer_inv.get("GOOSE", 0) > 0 or shed.get("GOOSE", 0) > 0):
                        target_coop = (cx, cy)
                        break
                    if ct.get("animal") == "GOOSE":
                        needs_feed = not ct.get("fed_today", False) and (farmer_inv.get("WHEAT", 0) > 0 or shed.get("WHEAT", 0) > 0)
                        needs_care = not ct.get("cared_today", False)
                        has_yield = ct.get("yield_units", 0) > 0
                        has_fert = ct.get("fertilizer_available", False)
                        if needs_feed or needs_care or has_yield or has_fert:
                            target_coop = (cx, cy)
                            break

            if target_coop is not None:
                needs_shed_first = False
                ct = tiles[target_coop[1]][target_coop[0]]
                if isinstance(ct, dict) and ct.get("kind") == "COOP":
                    if "animal" not in ct and farmer_inv.get("GOOSE", 0) == 0 and shed.get("GOOSE", 0) > 0:
                        needs_shed_first = True
                    elif ct.get("animal") == "GOOSE" and not ct.get("fed_today", False) and farmer_inv.get("WHEAT", 0) == 0 and shed.get("WHEAT", 0) > 0:
                        needs_shed_first = True

                nav_target = (4, 4) if needs_shed_first else target_coop
                tx, ty = nav_target
                dx = tx - farmer_pos[0]
                dy = ty - farmer_pos[1]
                if dx > 0: actions[0] = ["EAST"]
                elif dx < 0: actions[0] = ["WEST"]
                elif dy > 0: actions[0] = ["SOUTH"]
                elif dy < 0: actions[0] = ["NORTH"]
                farmer_handled_livestock = True

        # ======================================================================
        # CROP & GENERAL FIELD WORKERS (HANDS + FARMER IF LIVESTOCK DONE)
        # ======================================================================
        plantable_seeds = seeds.get(plant_crop, 0) if plant_crop else 0
        pending_tasks = self.get_pending_tasks(tiles, day, plant_crop, plantable_seeds)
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
                        macro_planner.melons_planted += 1
                elif act == "BUILD_COOP":
                    actions[w_idx] = ["BUILD_COOP"]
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
                tx, ty = target
                dx = tx - cur_pos[0]
                dy = ty - cur_pos[1]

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


# ==============================================================================
# 4. MARKET MANAGER WITH LIVESTOCK & PRICE ARBITRAGE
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

        # 2. PROACTIVE WHEAT FEED PURCHASE (Keep shed stocked with wheat)
        wheat_in_shed = shed.get("WHEAT", 0)
        coops_built = sum(
            1 for (cx, cy) in COOP_SLOTS
            if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("kind") == "COOP"
        )
        # Ensure at least 8-12 wheat in shed for upcoming and active geese
        if day < 28 and wheat_in_shed < 8 and simulated_money >= 400:
            buy_wheat_qty = 10 - wheat_in_shed
            orders.append(["BUY_PRODUCT", "WHEAT", buy_wheat_qty])
            simulated_money -= buy_wheat_qty * 25
            if len(orders) >= 10:
                return orders

        # 3. BUY_LAND
        if should_buy_land:
            orders.append(["BUY_LAND"])
            if len(orders) >= 10:
                return orders

        # 4. LIVESTOCK: BUY_ANIMAL GOOSE
        geese_on_board = sum(
            1 for (cx, cy) in COOP_SLOTS
            if isinstance(tiles[cy][cx], dict) and tiles[cy][cx].get("animal") == "GOOSE"
        )
        geese_in_shed = shed.get("GOOSE", 0)

        if coops_built > (geese_on_board + geese_in_shed) and day <= 15:
            if simulated_money >= 450:
                orders.append(["BUY_ANIMAL", "GOOSE", 1])
                simulated_money -= 300
                if len(orders) >= 10:
                    return orders

        # 5. BUY_SEED (Crop planting)
        if crop_to_buy and empty_tiles_count > 0 and day < 27:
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

        # 6. SELL PRODUCE IN SHED
        is_liquidation_phase = (day >= 28)
        shed_total_items = sum(v for k, v in shed.items() if k in PRODUCTS)

        for product in PRODUCTS:
            qty = shed.get(product, 0)
            if qty <= 0:
                continue

            current_p = market_prices.get(product, 25)
            should_sell = False
            if is_liquidation_phase:
                should_sell = True
            elif shed_total_items >= 40:
                should_sell = True
            elif product in ("EGG", "FERTILIZER"):
                should_sell = True
            elif product == "MELON" and current_p >= 150:
                should_sell = True
            elif product == "CARROT" and current_p >= 25:
                should_sell = True
            elif product == "WHEAT" and current_p >= 18:
                # Protect wheat feed reserve for geese
                if geese_on_board > 0 and qty <= 8:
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
PLANNER = MacroPlanner()
ROUTER = TaskRouter()
MARKET_MGR = MarketManager()

def agent(obs):
    """
    Main agent function conforming to Kaggle Environments interface.
    """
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

    # 2. Macro Decisions
    should_buy_land = PLANNER.decide_land_expansion(money, unlocked, active_tiles_count, day)
    
    plant_crop = PLANNER.select_crop_to_plant_from_inventory(day, seeds)
    crop_to_buy = PLANNER.select_crop_to_buy(day, money, unlocked_shops)
    if plant_crop is None and crop_to_buy is not None:
        plant_crop = crop_to_buy

    target_hands = PLANNER.calculate_labor_requirement(day, active_tiles_count + empty_tiles_count, money)

    # 3. Market Orders
    market_orders = MARKET_MGR.generate_market_orders(
        day=day,
        hour=hour,
        money=money,
        hires_today=hires_today,
        target_hands=target_hands,
        should_buy_land=should_buy_land,
        crop_to_buy=crop_to_buy,
        empty_tiles_count=empty_tiles_count,
        seeds=seeds,
        shed=shed,
        market_prices=market_prices,
        tiles=tiles,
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
        macro_planner=PLANNER,
    )

    return {
        "farmer": farmer_action,
        "hands": hands_actions,
        "market": market_orders,
    }
