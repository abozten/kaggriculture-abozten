"""
Upgraded Paired-Seed Evaluation Harness for Kaggriculture with Sub 40 Telemetry.
Tracks:
1. Paired-seed Win Rate with Wilson 95% CI
2. Drain Utilization: Actual town consumption / Maximum possible town demand
3. Agent Supply Share: Our market sales / (Our + Rival sales)
4. Drain Economic Capture: Realized revenue above price floor ($1) attributable to town drain
5. Realized VWAP Efficiency: Realized revenue / Counterfactual peak revenue in 4-step drain windows
6. Farm Integrity: Weeds spawned, escaped livestock, and worker idle fractions
"""

import time
import math
import argparse
from typing import List, Dict, Any, Tuple
import numpy as np
from kaggle_environments import make

SHOPS = {
    "BAKERY": {"EGG": 1, "WHEAT": 1},
    "PIZZA_SHOP": {"MILK": 1, "TOMATO": 1, "WHEAT": 1},
    "BRUNCH_SPOT": {"EGG": 1, "WHEAT": 1, "STRAWBERRY": 1},
    "YARN_STORE": {"WOOL": 2},
    "ICE_CREAM_SHOP": {"STRAWBERRY": 1, "MILK": 1, "WHEAT": 1},
    "PET_CAFE": {"CARROT": 2},
    "SMOOTHIE_SHOP": {"STRAWBERRY": 1, "MILK": 1},
    "FARMERS_MARKET": {"WHEAT": 1, "CARROT": 1, "TOMATO": 1, "STRAWBERRY": 1},
}

ALL_PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"]


def wilson_interval(wins: float, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Calculates 95% Wilson score confidence interval for a binomial proportion."""
    if total == 0:
        return 0.0, 0.0
    p = wins / total
    denominator = 1 + (z ** 2) / total
    centre = (p + (z ** 2) / (2 * total)) / denominator
    spread = (z / denominator) * math.sqrt((p * (1 - p) / total) + ((z ** 2) / (4 * (total ** 2))))
    return max(0.0, centre - spread), min(1.0, centre + spread)


def analyze_episode_telemetry(env, seat: int) -> Dict[str, Any]:
    """Analyzes exact town drain capture, market supply share, and farm integrity for candidate seat."""
    cand_seat = seat
    opp_seat = 1 - seat

    max_possible_drain = 0
    actual_town_drain = 0
    cand_sales = {p: 0 for p in ALL_PRODUCTS}
    opp_sales = {p: 0 for p in ALL_PRODUCTS}
    cand_revenue = 0
    cand_scarcity_revenue = 0  # Revenue above $1 floor

    cand_realized_rev = 0
    cand_potential_peak_rev = 0

    prev_inv = {p: 10000 for p in ALL_PRODUCTS}

    # Track 4-step windows for VWAP efficiency
    epoch_sales = []
    epoch_prices = {p: [] for p in ALL_PRODUCTS}

    worker_steps = 0
    worker_idle_steps = 0

    for step_idx, step_data in enumerate(env.steps):
        s_cand = step_data[cand_seat]
        obs = s_cand.get("observation") or {}
        market = obs.get("market") or {}
        inv = market.get("inventory") or {}
        prices = market.get("prices") or {}
        town = obs.get("town") or {}
        unlocked_shops = town.get("unlocked_shops") or []

        # Record prices for VWAP
        for p in ALL_PRODUCTS:
            if p in prices:
                epoch_prices[p].append(prices[p])

        # Track market actions submitted
        cand_action = s_cand.get("action") or {}
        s_opp = step_data[opp_seat]
        opp_action = s_opp.get("action") or {}

        cand_mkt = cand_action.get("market") or []
        for o in cand_mkt:
            if len(o) >= 3 and o[0] == "SELL":
                prod, qty = o[1], int(o[2])
                if prod in ALL_PRODUCTS and qty > 0:
                    unit_p = prices.get(prod, 1)
                    cand_sales[prod] += qty
                    rev = qty * unit_p
                    cand_revenue += rev
                    cand_scarcity_revenue += qty * max(0, unit_p - 1)
                    epoch_sales.append((prod, qty, unit_p))

        opp_mkt = opp_action.get("market") or []
        for o in opp_mkt:
            if len(o) >= 3 and o[0] == "SELL":
                prod, qty = o[1], int(o[2])
                if prod in ALL_PRODUCTS and qty > 0:
                    opp_sales[prod] += qty

        # Track worker idle moves
        farmer_act = cand_action.get("farmer") or ["PASS"]
        hands_act = cand_action.get("hands") or []
        all_workers = [farmer_act] + hands_act
        for w in all_workers:
            worker_steps += 1
            if not w or w[0] == "PASS":
                worker_idle_steps += 1

        # Track town drain at step boundaries
        # Town center drain at step % 24 == 0 (starts step 0)
        demand_this_step = {p: 0 for p in ALL_PRODUCTS}
        if step_idx > 0 and step_idx % 24 == 0:
            for p in ALL_PRODUCTS:
                demand_this_step[p] += 1

        # Town shops drain at step % 4 == 0 (starts step 72+)
        if step_idx >= 72 and step_idx % 4 == 0:
            for shop_name in unlocked_shops:
                demands = SHOPS.get(shop_name, {})
                for p, amt in demands.items():
                    if p in demand_this_step:
                        demand_this_step[p] += amt

        for p, d in demand_this_step.items():
            if d > 0:
                max_possible_drain += d
                # Actual drain is bounded by inventory before drain
                actual_drain = min(d, prev_inv.get(p, 10000))
                actual_town_drain += actual_drain

        prev_inv = dict(inv)

        # End of 4-step epoch: evaluate VWAP efficiency
        if step_idx > 0 and step_idx % 4 == 0:
            for prod, qty, p_exec in epoch_sales:
                cand_realized_rev += qty * p_exec
                peak_p = max(epoch_prices[prod]) if epoch_prices[prod] else p_exec
                cand_potential_peak_rev += qty * peak_p
            epoch_sales.clear()
            for p in ALL_PRODUCTS:
                epoch_prices[p].clear()

    # Final farm inspection for weeds, plant deaths, and animals
    final_obs = env.steps[-1][cand_seat]["observation"]
    final_farm = final_obs["farms"][cand_seat]
    weeds_count = 0
    animals_count = 0
    for row in final_farm["tiles"]:
        for tile in row:
            if isinstance(tile, dict):
                if tile.get("kind") == "WEED":
                    weeds_count += 1
                elif tile.get("animal"):
                    animals_count += 1

    # Track plant deaths vs exogenous weed spawns by inspecting tile transitions at day boundaries
    missed_water_deaths = 0
    exogenous_weeds = 0
    for step_idx in range(23, len(env.steps) - 1, 24):
        prev_farm = env.steps[step_idx][cand_seat]["observation"]["farms"][cand_seat]
        next_farm = env.steps[step_idx + 1][cand_seat]["observation"]["farms"][cand_seat]
        for y in range(10):
            for x in range(10):
                p_t = prev_farm["tiles"][y][x]
                n_t = next_farm["tiles"][y][x]
                if isinstance(n_t, dict) and n_t.get("kind") == "WEED":
                    if isinstance(p_t, dict) and p_t.get("kind") == "PLANT":
                        missed_water_deaths += 1
                    elif p_t is None:
                        exogenous_weeds += 1

    total_cand_sold = sum(cand_sales.values())
    total_opp_sold = sum(opp_sales.values())
    tot_market_sold = total_cand_sold + total_opp_sold

    drain_utilization = (actual_town_drain / max(1, max_possible_drain)) * 100
    supply_share = (total_cand_sold / max(1, tot_market_sold)) * 100
    vwap_eff = (cand_realized_rev / max(1, cand_potential_peak_rev)) * 100 if cand_potential_peak_rev > 0 else 100.0
    idle_rate = (worker_idle_steps / max(1, worker_steps)) * 100

    return {
        "drain_utilization": drain_utilization,
        "supply_share": supply_share,
        "cand_sold_units": total_cand_sold,
        "opp_sold_units": total_opp_sold,
        "scarcity_revenue": cand_scarcity_revenue,
        "vwap_efficiency": vwap_eff,
        "weeds_count": weeds_count,
        "missed_water_deaths": missed_water_deaths,
        "exogenous_weeds": exogenous_weeds,
        "live_animals": animals_count,
        "idle_rate": idle_rate,
        "max_drain": max_possible_drain,
        "actual_drain": actual_town_drain,
    }


def evaluate_paired_matchups(
    agent_path: str = "main.py",
    baseline_path: str = "starter",
    episodes: int = 5,
    seed_base: int = 1000,
):
    print("=" * 82)
    print(f"PAIRED-SEED BENCHMARK: Candidate [{agent_path}] vs Baseline [{baseline_path}]")
    print(f"Total Games: {episodes * 2} ({episodes} as Seat P0, {episodes} as Seat P1 across identical seeds)")
    print("=" * 82)

    results = []
    telemetry_list = []
    latencies = []

    for ep in range(episodes):
        seed = seed_base + ep * 37

        for seat in [0, 1]:
            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
            agents = [agent_path, baseline_path] if seat == 0 else [baseline_path, agent_path]

            # Invariant assertion: verify seat index assignment
            if seat == 0:
                assert agents[0] == agent_path and agents[1] == baseline_path
            else:
                assert agents[0] == baseline_path and agents[1] == agent_path

            t0 = time.perf_counter()
            env.run(agents)
            step_ms = ((time.perf_counter() - t0) / 720) * 1000
            latencies.append(step_ms)

            s0 = env.steps[-1][0]
            s1 = env.steps[-1][1]

            cand_score = s0.reward if seat == 0 else s1.reward
            base_score = s1.reward if seat == 0 else s0.reward
            cand_status = s0.status if seat == 0 else s1.status

            if cand_score > base_score:
                outcome = 1.0
                label = "WIN "
            elif cand_score == base_score:
                outcome = 0.5
                label = "TIE "
            else:
                outcome = 0.0
                label = "LOSS"

            margin = cand_score - base_score
            telem = analyze_episode_telemetry(env, seat)
            telemetry_list.append(telem)

            results.append({
                "seed": seed,
                "seat": seat,
                "outcome": outcome,
                "margin": margin,
                "cand_score": cand_score,
                "base_score": base_score,
                "status": cand_status,
                "ms": step_ms,
            })

            print(f"[Seed {seed:5d}|P{seat}] Cand: ${cand_score:7,.0f} | Base: ${base_score:7,.0f} | Margin: {margin:+7,.0f} | {label} | SupplyShare: {telem['supply_share']:4.1f}% | VWAP-Eff: {telem['vwap_efficiency']:4.1f}% | Idle: {telem['idle_rate']:4.1f}%")

    # Aggregations
    total_games = len(results)
    wins = sum(1 for r in results if r["outcome"] == 1.0)
    ties = sum(1 for r in results if r["outcome"] == 0.5)
    losses = sum(1 for r in results if r["outcome"] == 0.0)
    effective_wins = wins + 0.5 * ties
    win_rate = (effective_wins / total_games) * 100

    ci_lo, ci_hi = wilson_interval(effective_wins, total_games)

    cand_scores = [r["cand_score"] for r in results]
    base_scores = [r["base_score"] for r in results]
    margins = [r["margin"] for r in results]

    mean_supply_share = np.mean([t["supply_share"] for t in telemetry_list])
    mean_drain_util = np.mean([t["drain_utilization"] for t in telemetry_list])
    mean_scarcity_rev = np.mean([t["scarcity_revenue"] for t in telemetry_list])
    mean_vwap_eff = np.mean([t["vwap_efficiency"] for t in telemetry_list])
    mean_idle = np.mean([t["idle_rate"] for t in telemetry_list])
    mean_weeds = np.mean([t["weeds_count"] for t in telemetry_list])
    mean_missed_water = np.mean([t["missed_water_deaths"] for t in telemetry_list])
    mean_exogenous = np.mean([t["exogenous_weeds"] for t in telemetry_list])
    mean_animals = np.mean([t["live_animals"] for t in telemetry_list])

    print("\n" + "=" * 82)
    print("STATISTICAL BENCHMARK SUMMARY (Sub 40 Telemetry Focus)")
    print("=" * 82)
    print(f"Record:                 {wins} Wins / {ties} Ties / {losses} Losses out of {total_games} games")
    print(f"Win Probability:        {win_rate:.1f}% (95% CI: [{ci_lo * 100:.1f}%, {ci_hi * 100:.1f}%])")
    print(f"Mean Score:             Candidate: ${np.mean(cand_scores):,.0f}  |  Baseline: ${np.mean(base_scores):,.0f}")
    print(f"Mean Win Margin:        ${np.mean(margins):+,.0f}")
    print(f"Agent Supply Share:     {mean_supply_share:.1f}% (Our sales vs Total market sales)")
    print(f"Drain Utilization:      {mean_drain_util:.1f}% (Town absorption of available capacity)")
    print(f"Drain Economic Capture: ${mean_scarcity_rev:,.0f} (Realized revenue above $1 price floor)")
    print(f"VWAP Efficiency:        {mean_vwap_eff:.1f}% (Realized vs Peak price in 4-step windows)")
    print(f"Worker Idle Rate:       {mean_idle:.1f}%")
    print(f"Farm Integrity:         Total Weeds: {mean_weeds:.1f} (Missed-water: {mean_missed_water:.1f}, Exogenous: {mean_exogenous:.1f}) | Live Animals: {mean_animals:.1f}")
    print(f"Average Turn Latency:   {np.mean(latencies):.2f} ms")
    print(f"Errors / Forfeits:      {sum(1 for r in results if r['status'] != 'DONE')}/{total_games}")
    print("=" * 82)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Paired-Seed Evaluation Harness")
    parser.add_argument("--candidate", type=str, default="main.py", help="Candidate agent file")
    parser.add_argument("--baseline", type=str, default="starter", help="Baseline agent name or path")
    parser.add_argument("--episodes", type=int, default=5, help="Number of paired episodes (total games = 2x)")
    parser.add_argument("--seed", type=int, default=1000, help="Base seed")
    args = parser.parse_args()

    evaluate_paired_matchups(
        agent_path=args.candidate,
        baseline_path=args.baseline,
        episodes=args.episodes,
        seed_base=args.seed,
    )

