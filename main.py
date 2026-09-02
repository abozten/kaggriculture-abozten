"""
Kaggriculture Operations Research Baseline Agent.
Designed for high-throughput, market-elasticity-aware autonomous farm management.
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

PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]

LAND_ORDER = ["NE", "SW", "SE"]
LAND_PRICES = [1000, 2000, 4000]

SHED_ACCESS_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]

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
        self.max_melons = 24  # 24 * 6 = 144 melons (safe under T=300 to avoid crash)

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
        
        # Don't expand late in the season
        if day > 20:
            return False
            
        # Only buy land when current unlocked land is decently utilized (>= 50%)
        current_capacity = num_unlocked * 25
        if active_tiles < (current_capacity * 0.45):
            return False

        return money >= (cost + safety_buffer)

    def select_crop_to_plant_from_inventory(self, day: int, seeds: Dict[str, int]) -> Optional[str]:
        """
        Prioritizes which seed currently in inventory to plant.
        """
        remaining_days = (TOTAL_DAYS - 1) - day
        
        # Day 27+: No new plantings
        if remaining_days < 3:
            return None
            
        # If day <= 17 and we have melons and haven't capped
        if day <= 17 and seeds.get("MELON", 0) > 0 and self.melons_planted < self.max_melons:
            return "MELON"
            
        # Fast crops
        if seeds.get("CARROT", 0) > 0:
            return "CARROT"
        if seeds.get("WHEAT", 0) > 0:
            return "WHEAT"
            
        # Any remaining owned seeds that can mature
        for crop in ["MELON", "CARROT", "WHEAT"]:
            if seeds.get(crop, 0) > 0:
                req_days = CROPS[crop]["first_yield_day"]
                if remaining_days >= req_days:
                    return crop
                    
        return None

    def select_crop_to_buy(self, day: int, money: float) -> Optional[str]:
        remaining_days = (TOTAL_DAYS - 1) - day
        
        # Day 27+: No new plantings
        if remaining_days < 3:
            return None
            
        # Day 25-26: Carrots only (3 days turnaround)
        if remaining_days < 4:
            if money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            return None

        # Day 18 to 24: Wheat / Carrot
        if remaining_days < 10:
            if money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            elif money >= CROPS["WHEAT"]["seed"]:
                return "WHEAT"
            return None

        # Early season (Day 0 to 17): High value Melons
        if day <= 17 and self.melons_planted < self.max_melons and money >= (CROPS["MELON"]["seed"] + 300):
            return "MELON"
            
        # Standard crops
        if money >= CROPS["CARROT"]["seed"]:
            return "CARROT"
        elif money >= CROPS["WHEAT"]["seed"]:
            return "WHEAT"
        return None

    def calculate_labor_requirement(self, day: int, active_tiles_count: int, money: float) -> int:
        if active_tiles_count == 0:
            return 1
        needed_workers = max(1, (active_tiles_count + 7) // 8)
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
# 3. MULTI-AGENT TASK ROUTER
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
        """
        Returns list of (x, y, action_type, priority, extra_arg).
        1: HARVEST ready crops
        2: WATER unwatered plants
        3: DIG weeds
        4: PLANT seeds
        """
        tasks: List[Tuple[int, int, str, int, Optional[str]]] = []
        seeds_left = plantable_seeds

        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                tile = tiles[y][x]
                if tile == "LOCKED":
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
        plant_crop: Optional[str],
        seeds: Dict[str, int],
        macro_planner: MacroPlanner,
    ) -> Tuple[List[str], List[List[str]]]:
        self._reset_if_new_day(day)
        
        num_hands = len(hands_pos)
        total_workers = 1 + num_hands
        all_positions = [farmer_pos] + hands_pos

        plantable_seeds = seeds.get(plant_crop, 0) if plant_crop else 0
        pending_tasks = self.get_pending_tasks(tiles, day, plant_crop, plantable_seeds)
        
        # Map of (x, y) -> (action_type, extra_arg)
        task_map: Dict[Tuple[int, int], Tuple[str, Optional[str]]] = {
            (t[0], t[1]): (t[2], t[4]) for t in pending_tasks
        }
        claimed_targets: Set[Tuple[int, int]] = set()

        actions: List[List[str]] = [["PASS"] for _ in range(total_workers)]

        # Step 1: Immediate action if already standing on target
        for w_idx, pos in enumerate(all_positions):
            p_tuple = (pos[0], pos[1])
            if p_tuple in task_map:
                act, arg = task_map[p_tuple]
                if act == "PLANT":
                    actions[w_idx] = ["PLANT", arg]
                    if arg == "MELON":
                        macro_planner.melons_planted += 1
                else:
                    actions[w_idx] = [act]
                
                del task_map[p_tuple]
                self.worker_targets[w_idx] = None
                claimed_targets.add(p_tuple)

        # Step 2: Navigate to nearest unclaimed task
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

                if dx > 0:
                    actions[w_idx] = ["EAST"]
                elif dx < 0:
                    actions[w_idx] = ["WEST"]
                elif dy > 0:
                    actions[w_idx] = ["SOUTH"]
                elif dy < 0:
                    actions[w_idx] = ["NORTH"]
            else:
                # Idle: return towards shed
                shed_dists = [(abs(cur_pos[0] - sx) + abs(cur_pos[1] - sy), (sx, sy)) for (sx, sy) in SHED_ACCESS_TILES]
                shed_dists.sort()
                sx, sy = shed_dists[0][1]
                dx = sx - cur_pos[0]
                dy = sy - cur_pos[1]
                
                if dx > 0:
                    actions[w_idx] = ["EAST"]
                elif dx < 0:
                    actions[w_idx] = ["WEST"]
                elif dy > 0:
                    actions[w_idx] = ["SOUTH"]
                elif dy < 0:
                    actions[w_idx] = ["NORTH"]
                else:
                    actions[w_idx] = ["PASS"]

        return actions[0], actions[1:]


# ==============================================================================
# 4. MARKET MANAGER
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

        # 2. BUY_LAND
        if should_buy_land:
            orders.append(["BUY_LAND"])
            if len(orders) >= 10:
                return orders

        # 3. BUY_SEED (if we need more seeds)
        if crop_to_buy and empty_tiles_count > 0 and day < 27:
            current_seed_count = sum(seeds.values())
            needed_seeds = empty_tiles_count - current_seed_count
            if needed_seeds > 0:
                seed_cost = CROPS[crop_to_buy]["seed"]
                # Keep a safety reserve of 200 coins for hires
                available_cash = max(0.0, simulated_money - 200.0)
                can_afford = int(available_cash // seed_cost)
                buy_qty = min(needed_seeds, can_afford, 20)
                if buy_qty > 0:
                    orders.append(["BUY_SEED", crop_to_buy, buy_qty])
                    simulated_money -= buy_qty * seed_cost
                    if len(orders) >= 10:
                        return orders

        # 4. SELL produce in shed
        for product in PRODUCTS:
            qty = shed.get(product, 0)
            if qty > 0:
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

    # Reset on first turn of the game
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
    
    # What seed do we plant? Use owned seeds first, otherwise decide what to buy
    plant_crop = PLANNER.select_crop_to_plant_from_inventory(day, seeds)
    crop_to_buy = PLANNER.select_crop_to_buy(day, money)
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
    )

    # 4. Multi-Agent Task Routing
    farmer_action, hands_actions = ROUTER.plan_unit_actions(
        farmer_pos=farmer_pos,
        hands_pos=hands_pos,
        tiles=tiles,
        day=day,
        plant_crop=plant_crop,
        seeds=seeds,
        macro_planner=PLANNER,
    )

    return {
        "farmer": farmer_action,
        "hands": hands_actions,
        "market": market_orders,
    }

