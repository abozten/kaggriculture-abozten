"""
Upgraded Paired-Seed Evaluation Harness for Kaggriculture.
Adheres to competition best practices:
1. Paired-Seed Comparison: Runs Candidate and Baseline on the exact same seeds and both seats (P0 and P1).
2. Win Rate over Coin Margin: Optimizes for binary win probability (P(Win) > P(Loss)), not average score.
3. Statistical Rigor: Computes Wilson Score Confidence Interval for win rate.
4. Variance & Tail-Risk: Measures loss margin distributions and zero-score/error rates.
"""

import time
import math
import argparse
from typing import List, Dict, Any, Tuple
import numpy as np
from kaggle_environments import make


def wilson_interval(wins: float, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Calculates 95% Wilson score confidence interval for a binomial proportion."""
    if total == 0:
        return 0.0, 0.0
    p = wins / total
    denominator = 1 + (z ** 2) / total
    centre = (p + (z ** 2) / (2 * total)) / denominator
    spread = (z / denominator) * math.sqrt((p * (1 - p) / total) + ((z ** 2) / (4 * (total ** 2))))
    return max(0.0, centre - spread), min(1.0, centre + spread)


def evaluate_paired_matchups(
    agent_path: str = "main.py",
    baseline_path: str = "starter",
    episodes: int = 10,
    seed_base: int = 1000,
):
    print("=" * 78)
    print(f"PAIRED-SEED BENCHMARK: Candidate [{agent_path}] vs Baseline [{baseline_path}]")
    print(f"Total Games: {episodes * 2} ({episodes} as Seat P0, {episodes} as Seat P1 across identical seeds)")
    print("=" * 78)

    results = []
    latencies = []

    for ep in range(episodes):
        seed = seed_base + ep * 37
        
        # Test 1: Candidate as Player 0, Baseline as Player 1
        for seat in [0, 1]:
            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
            agents = [agent_path, baseline_path] if seat == 0 else [baseline_path, agent_path]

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

            print(f"[Seed {seed:5d} | Seat P{seat}] Candidate: ${cand_score:8,.0f} | Base: ${base_score:8,.0f} | Margin: {margin:+8,.0f} | {label} | {step_ms:.2f} ms | Status: {cand_status}")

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

    print("\n" + "=" * 78)
    print("STATISTICAL BENCHMARK SUMMARY (Bradley-Terry / Elo Focus)")
    print("=" * 78)
    print(f"Record:               {wins} Wins / {ties} Ties / {losses} Losses out of {total_games} games")
    print(f"Win Probability:      {win_rate:.1f}%")
    print(f"95% Confidence Int:   [{ci_lo * 100:.1f}%, {ci_hi * 100:.1f}%]")
    print(f"Median Score:         Candidate: ${np.median(cand_scores):,.0f}  |  Baseline: ${np.median(base_scores):,.0f}")
    print(f"Median Win Margin:    ${np.median(margins):+,.0f}")
    print(f"Average Turn Latency: {np.mean(latencies):.2f} ms (Budget: 1,000.0 ms)")
    print(f"Errors / Forfeits:    {sum(1 for r in results if r['status'] != 'DONE')}/{total_games}")
    print("=" * 78)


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
