"""
Market Manager: Market Order Generation, Seed Purchasing, Hand Hiring, and Liquidation.
"""

from typing import Dict, List, Any, Optional
from .config import CROPS, PRODUCTS

class MarketManager:
    def __init__(self):
        pass

    def generate_market_orders(
        self,
        day: int,
        hour: int,
        money: float,
        hires_today: int,
        target_hands: int,
        should_buy_land: bool,
        planned_crop: Optional[str],
        empty_tiles_count: int,
        seeds: Dict[str, int],
        shed: Dict[str, int],
        market_prices: Dict[str, int],
    ) -> List[List[Any]]:
        """
        Generates up to 10 market actions per turn.
        Order priority:
        1. HIRE farm hands at start of day (hour == 0 or when under target)
        2. BUY_LAND if expansion criteria met
        3. BUY_SEED for empty tiles
        4. SELL shed produce for cash
        """
        orders: List[List[Any]] = []
        simulated_money = money

        # 1. HIRE hands (at start of day)
        if hires_today < target_hands and hour <= 1:
            hands_to_hire = target_hands - hires_today
            # Queue up to remaining hand count
            for _ in range(min(hands_to_hire, 5)):
                orders.append(["HIRE"])
                if len(orders) >= 10:
                    return orders

        # 2. BUY_LAND
        if should_buy_land:
            orders.append(["BUY_LAND"])
            if len(orders) >= 10:
                return orders

        # 3. BUY_SEED
        if planned_crop and empty_tiles_count > 0 and day < 27:
            current_seed_count = seeds.get(planned_crop, 0)
            needed_seeds = empty_tiles_count - current_seed_count
            if needed_seeds > 0:
                seed_cost = CROPS[planned_crop]["seed"]
                can_afford = int(simulated_money // seed_cost)
                buy_qty = min(needed_seeds, can_afford, 30)
                if buy_qty > 0:
                    orders.append(["BUY_SEED", planned_crop, buy_qty])
                    simulated_money -= buy_qty * seed_cost
                    if len(orders) >= 10:
                        return orders

        # 4. SELL produce sitting in the shed
        # Check all products in shed and sell them to convert to cash
        for product in PRODUCTS:
            qty = shed.get(product, 0)
            if qty > 0:
                orders.append(["SELL", product, qty])
                if len(orders) >= 10:
                    break

        return orders[:10]

