"""
Sub 40 Market Microstructure Engine:
1. Phase-Aware Economic Urgency Scoring (No Hard Bans):
   sellScore(o) = V_execution(o, t) + V_capacity(o) + V_deadline(o) - V_wait(o, t)
2. Marginal-Value 10-Slot Order Compiler:
   Ranks mandatory unwinds, liquidity-critical buys, and value-maximizing sales
   to strictly maximize total net proceeds without empty queue slots.
"""

from typing import Dict, List, Tuple, Any, Optional

ALL_PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
PERISHABLES = ("MILK", "WOOL", "STRAWBERRY", "MELON", "EGG", "CARROT", "TOMATO")


def get_next_drain_peak_step(step: int) -> int:
    """Returns the next step where step % 4 == 1 (immediately after town drain)."""
    rem = step % 4
    if rem == 1:
        return step
    elif rem == 0:
        return step + 1
    elif rem == 2:
        return step + 3
    else:  # rem == 3
        return step + 2


def estimate_peak_drain_price(item: str, current_price: int, current_inv: int, step: int, town_shops: List[str]) -> int:
    """Estimates the price of `item` at the next post-drain peak (step % 4 == 1)."""
    # If currently at peak, price is current price
    if step % 4 == 1:
        return current_price

    # Estimate drain magnitude
    drain_amt = 0
    # Town center drain
    next_step = step + 1
    if next_step % 24 == 0 and item != "FERTILIZER":
        drain_amt += 1

    # Town shops drain
    for shop in town_shops:
        if shop == "BAKERY" and item in ("EGG", "WHEAT"):
            drain_amt += 1
        elif shop == "PIZZA_SHOP" and item in ("MILK", "TOMATO", "WHEAT"):
            drain_amt += 1
        elif shop == "BRUNCH_SPOT" and item in ("EGG", "WHEAT", "STRAWBERRY"):
            drain_amt += 1
        elif shop == "YARN_STORE" and item == "WOOL":
            drain_amt += 2
        elif shop == "ICE_CREAM_SHOP" and item in ("STRAWBERRY", "MILK", "WHEAT"):
            drain_amt += 1
        elif shop == "PET_CAFE" and item == "CARROT":
            drain_amt += 2
        elif shop == "SMOOTHIE_SHOP" and item in ("STRAWBERRY", "MILK"):
            drain_amt += 1
        elif shop == "FARMERS_MARKET" and item in ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY"):
            drain_amt += 1

    if drain_amt == 0:
        return current_price

    # Price generally increases by ~1-3 per drain if inventory is near or below 10,000
    if current_inv <= 10000:
        price_bump = min(5, max(1, drain_amt // 2 + 1))
        return current_price + price_bump
    return current_price + 1


def calculate_sell_urgency(
    item: str,
    qty: int,
    step: int,
    current_price: int,
    current_inv: int,
    shed_count: int,
    cash: float,
    cash_target: float,
    town_shops: List[str],
) -> float:
    """
    Computes sellScore(o) = V_execution + V_capacity + V_deadline - V_wait.
    Positive score -> sell now.
    Negative score -> hold for better phase / drain window.
    """
    if qty <= 0:
        return -1e9

    unit_p = max(1, current_price)
    v_exec = qty * unit_p

    # Terminal liquidation (step >= 710): unconditional maximum urgency
    if step >= 710:
        return 1e6 + v_exec

    # Expected value if waiting for next post-drain peak
    peak_p = estimate_peak_drain_price(item, unit_p, current_inv, step, town_shops)
    steps_to_wait = get_next_drain_peak_step(step) - step
    # Small discount for waiting risk (opponent might sell first or fill demand)
    rival_discount = 0.05 * steps_to_wait
    v_wait = qty * peak_p * (1.0 - rival_discount)

    # Capacity urgency: if shed is crowded, holding goods is hazardous
    v_capacity = 0.0
    if shed_count >= 80:
        overhang = shed_count - 80
        # Danger increases sharply near 100
        v_capacity = overhang * unit_p * 0.4
        if step % 24 >= 21:  # Nearing end of day drop window
            v_capacity += overhang * unit_p * 0.6

    # Liquidity urgency: do we urgently need cash for land, hires, or seeds?
    v_liquidity = 0.0
    if cash < cash_target:
        cash_deficit = cash_target - cash
        v_liquidity = min(v_exec, cash_deficit * 1.5)

    # Net sell score
    # At step % 4 == 1: v_exec == v_wait, so score is >= 0 + capacity + liquidity
    score = (v_exec - v_wait) + v_capacity + v_liquidity
    return score


def compile_economic_orders(
    raw_orders: List[List[Any]],
    projected_shed: Dict[str, int],
    step: int,
    current_prices: Dict[str, int],
    market_inv: Dict[str, int],
    cash: float,
    cash_target: float,
    town_shops: List[str],
    max_slots: int = 10,
) -> List[List[Any]]:
    """
    Compiles up to max_slots market orders:
    - Mandatory orders (arbitrage unwinds, essential seed buys) are retained with absolute priority.
    - Sales are evaluated via sellScore; only economically justified sales are admitted.
    - Orders are merged and deduplicated.
    """
    mandatory = []
    candidates = []

    shed_total = sum(projected_shed.values())

    for raw in raw_orders:
        if not raw or len(raw) < 2:
            continue
        order = list(raw)
        op = order[0]

        if op in ("BUY_SEED", "BUY_ANIMAL", "BUY_LAND", "HIRE"):
            # Infrastructure / asset buys
            mandatory.append(order)
        elif op == "BUY_PRODUCT":
            # Wheat pump or feed buy
            mandatory.append(order)
        elif op == "SELL":
            item = order[1]
            qty = max(0, int(order[2]))
            if qty <= 0:
                continue

            # Check if this is a mandatory unwind (e.g. dumped with huge blanket order n >= 900 or terminal step)
            if qty >= 900 or step >= 710:
                mandatory.append(order)
                continue

            p = current_prices.get(item, 1)
            inv_k = market_inv.get(item, 10000)
            score = calculate_sell_urgency(
                item=item,
                qty=qty,
                step=step,
                current_price=p,
                current_inv=inv_k,
                shed_count=shed_total,
                cash=cash,
                cash_target=cash_target,
                town_shops=town_shops,
            )

            # If score > 0, selling now is economically preferred over waiting
            if score > 0:
                candidates.append((score, order))

    # Sort optional sales by economic urgency score descending
    candidates.sort(key=lambda x: x[0], reverse=True)

    # Combine: mandatory first, then highest-scoring optional orders
    slots_left = max_slots - len(mandatory)
    admitted_sales = [c[1] for c in candidates[:max(0, slots_left)]]

    # Merge consecutive identical sales
    combined = mandatory + admitted_sales
    merged = []
    for o in combined:
        if (
            merged
            and merged[-1][0] == "SELL"
            and o[0] == "SELL"
            and len(merged[-1]) >= 3
            and len(o) >= 3
            and merged[-1][1] == o[1]
        ):
            merged[-1][2] = int(merged[-1][2]) + int(o[2])
        else:
            merged.append(o)

    return merged[:max_slots]

