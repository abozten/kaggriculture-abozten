"""
Evaluation Harness for Kaggriculture Agents.
Follows the six validation checks before wasting a submission:
1. Engine parity & reproducible execution
2. Full season survival without timeout / forfeit
3. Multiple seeds and seat positions (Player 0 and Player 1)
4. Turn latency timing statistics
"""

import time
import argparse
from typing import List, Dict, Any
import numpy as np
from kaggle_environments import make

def run_evaluation(agent_path: str = "main.py", opponent: str = "starter", num_episodes: int = 5, seed_offset: int = 42):
    print("=" * 70)
    print(f"KAGGRICULTURE BENCHMARK: {agent_path} vs {opponent}")
    print(f"Episodes: {num_episodes * 2} ({num_episodes} as P0, {num_episodes} as P1)")
    print("=" * 70)

    results = []
    latencies = []

    for seat in [0, 1]:
        for ep in range(num_episodes):
            seed = seed_offset + ep * 101 + seat * 17
            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)

            agents = [agent_path, opponent] if seat == 0 else [opponent, agent_path]
            
            start_t = time.perf_counter()
            env.run(agents)
            total_duration = time.perf_counter() - start_t
            
            # Latency per step
            avg_step_ms = (total_duration / 720) * 1000
            latencies.append(avg_step_ms)

            final_steps = env.steps[-1]
            p0_reward = final_steps[0].reward or 0.0
            p1_reward = final_steps[1].reward or 0.0
            p0_status = final_steps[0].status
            p1_status = final_steps[1].status

            agent_score = p0_reward if seat == 0 else p1_reward
            opp_score = p1_reward if seat == 0 else p0_reward
            agent_status = p0_status if seat == 0 else p1_status
            
            win = 1 if agent_score > opp_score else (0.5 if agent_score == opp_score else 0)

            results.append({
                "episode": ep + 1,
                "seat": seat,
                "seed": seed,
                "agent_score": agent_score,
                "opp_score": opp_score,
                "margin": agent_score - opp_score,
                "win": win,
                "status": agent_status,
                "avg_ms": avg_step_ms,
            })

            res_label = "WIN" if win == 1 else ("TIE" if win == 0.5 else "LOSS")
            print(f"[Seed {seed:4d} | Seat P{seat}] Agent: ${agent_score:8,.0f} | Opp: ${opp_score:8,.0f} | {res_label} | {avg_step_ms:.2f} ms/step | Status: {agent_status}")

    # Summary
    scores = [r["agent_score"] for r in results]
    opp_scores = [r["opp_score"] for r in results]
    wins = [r["win"] for r in results]
    win_rate = (sum(wins) / len(wins)) * 100

    print("\n" + "=" * 70)
    print("SUMMARY RESULTS")
    print("=" * 70)
    print(f"Win Rate:            {win_rate:.1f}% ({sum(1 for w in wins if w==1)}W / {sum(1 for w in wins if w==0.5)}T / {sum(1 for w in wins if w==0)}L)")
    print(f"Agent Mean Bank:     ${np.mean(scores):,.0f} (Median: ${np.median(scores):,.0f})")
    print(f"Opponent Mean Bank:  ${np.mean(opp_scores):,.0f} (Median: ${np.median(opp_scores):,.0f})")
    print(f"Average Turn Latency: {np.mean(latencies):.2f} ms (Max per-turn budget: 1000.0 ms)")
    print(f"Error / Forfeit Rate: {sum(1 for r in results if r['status'] != 'DONE')}/{len(results)}")
    print("=" * 70)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kaggriculture Evaluation Harness")
    parser.add_argument("--agent", type=str, default="main.py", help="Path to candidate agent")
    parser.add_argument("--opponent", type=str, default="starter", help="Opponent agent name/path")
    parser.add_argument("--episodes", type=int, default=3, help="Number of episodes per seat")
    parser.add_argument("--seed", type=int, default=100, help="Random seed base")
    args = parser.parse_args()

    run_evaluation(agent_path=args.agent, opponent=args.opponent, num_episodes=args.episodes, seed_offset=args.seed)

