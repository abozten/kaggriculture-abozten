"""
Macro Planner: Portfolio Optimization, Land Expansion, and Labor Sizing.
"""

from typing import Dict, List, Tuple, Any, Optional
from .config import (
    CROPS, ANIMALS, LAND_ORDER, LAND_PRICES,
    BOARD_SIZE, TOTAL_DAYS, get_hire_cost
)

class MacroPlanner:
    def __init__(self):
        # Track melon planting count across the season to prevent market crash
        self.melons_planted = 0
        self.max_melons = 24  # 24 * 6 = 144 melons, safe under T=300

    def decide_land_expansion(self, money: float, unlocked_quadrants: List[str], day: int) -> bool:
        """
        Determines whether to purchase the next quadrant.
        Returns True if BUY_LAND should be issued.
        """
        num_unlocked = len(unlocked_quadrants)
        if num_unlocked > len(LAND_ORDER):
            return False
        
        # Quadrant index to buy
        idx = num_unlocked - 1
        if idx >= len(LAND_PRICES):
            return False
        
        cost = LAND_PRICES[idx]
        
        # Buffer required to keep working capital for seeds and farm hands
        safety_buffer = 400
        if day > 22:
            # Don't expand late in the season; won't recoup investment
            return False
            
        return money >= (cost + safety_buffer)

    def select_crop_for_planting(self, day: int, empty_tile_count: int, money: float, current_seeds: Dict[str, int]) -> Optional[str]:
        """
        Operations Research Knapsack decision for crop selection based on:
        - Remaining days until end of season (day 29)
        - Market price saturation limit for Melons
        - Turnaround time vs cash generation
        """
        remaining_days = (TOTAL_DAYS - 1) - day
        
        # Day 27+: No new crops can reach profitable harvest and be sold
        if remaining_days < 3:
            return None
            
        # Day 25 to 26: Only Carrots (3 days to mature) can finish before day 29
        if remaining_days < 4:
            if money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            return None

        # Day 18 to 24: Wheat (4 days) or Carrot (3 days)
        if remaining_days < 10:
            # Alternate or pick based on seed cost / profit
            if money >= CROPS["CARROT"]["seed"]:
                return "CARROT"
            elif money >= CROPS["WHEAT"]["seed"]:
                return "WHEAT"
            return None

        # Early season (Day 0 to 17):
        # If we haven't hit the melon allocation quota and have budget, plant Melon!
        if self.melons_planted < self.max_melons and money >= CROPS["MELON"]["seed"]:
            return "MELON"
            
        # Secondary staple: Carrot and Wheat
        if money >= CROPS["CARROT"]["seed"]:
            return "CARROT"
        elif money >= CROPS["WHEAT"]["seed"]:
            return "WHEAT"
            
        return None

    def calculate_labor_requirement(self, day: int, active_tiles_count: int, money: float) -> int:
        """
        Determines the optimal number of farm hands to hire for today.
        Capacity model: 1 worker can handle ~10-12 tiles of movement + chores per day.
        Cost is super cheap (1, 1, 2, 3, 5, 8, 13...).
        """
        if active_tiles_count == 0:
            return 0
            
        # Target ~8-10 tiles per worker (1 farmer + k hands)
        needed_workers = max(1, (active_tiles_count + 8) // 9)
        target_hands = max(1, needed_workers - 1)
        
        # Hard limits based on day and money
        if day >= 28:
            # Near end of season, reduce hands to save cash
            target_hands = min(target_hands, 3)
        else:
            target_hands = min(target_hands, 7)
            
        # Check if we can afford the hands
        total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))
        while target_hands > 1 and total_hire_cost > (money * 0.2):
            target_hands -= 1
            total_hire_cost = sum(get_hire_cost(i) for i in range(target_hands))
            
        return max(1, target_hands)

