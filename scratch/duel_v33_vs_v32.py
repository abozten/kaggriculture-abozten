"""duel_v33_vs_v32.py: Direct Head-to-Head duel between Submission 33 (Candidate)
and Submission 32 (Opponent) across 100 matches (50 seeds x 2 seats).
"""
import json
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
import sys
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scratch.duel_v31 import run_single_match


def main():
    seeds_file = ROOT / 'scratch' / 'seeds_50.json'
    with open(seeds_file, 'r', encoding='utf-8') as f:
        seeds_data = json.load(f)
        
    cand_path = str(ROOT / 'submissions' / 'submission_33' / 'main.py')
    opp_path = str(ROOT / 'submissions' / 'submission_32' / 'main.py')
    
    jobs = []
    for sinfo in seeds_data:
        seed = sinfo['seed']
        arch = sinfo['archetype']
        for seat in (0, 1):
            jobs.append({
                'cand_path': cand_path,
                'opp_path': opp_path,
                'opp_name': 'v32',
                'category': arch,
                'archetype': arch,
                'seed': seed,
                'seat': seat  # seat 0 = v33 in seat 0; seat 1 = v33 in seat 1
            })
            
    print(f"Dueling V33 (GRPO) vs V32 across 100 matches (50 seeds, both seats)...", flush=True)
    t0 = time.time()
    results = []
    workers = min(10, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_single_match, j) for j in jobs]
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
    t1 = time.time()
    
    # In results: cand = V33, opp = V32
    v33_wins = sum(1 for r in results if r['margin'] > 0)
    ties = sum(1 for r in results if r['margin'] == 0)
    v32_wins = sum(1 for r in results if r['margin'] < 0)
    mean_margin = sum(r['margin'] for r in results) / len(results)
    mean_v33 = sum(r['cand_money'] for r in results) / len(results)
    mean_v32 = sum(r['opp_money'] for r in results) / len(results)
    
    print("\n" + "="*80)
    print(f"HEAD-TO-HEAD DUEL: Submission 33 (GRPO) vs Submission 32 ({t1 - t0:.1f}s)")
    print("="*80)
    print(f"Total Matches : {len(results)}")
    print(f"V33 Wins      : {v33_wins}")
    print(f"Ties          : {ties}")
    print(f"V32 Wins      : {v32_wins}")
    print(f"V33 Win Rate  : {v33_wins / len(results) * 100:.1f}%")
    print(f"Mean Margin   : {mean_margin:+,.1f} (V33 - V32)")
    print(f"Avg Score V33 : ${mean_v33:,.1f}")
    print(f"Avg Score V32 : ${mean_v32:,.1f}")
    
    by_arch = defaultdict(list)
    for r in results:
        arch = r.get('archetype') or r.get('category', 'Unknown')
        by_arch[arch].append(r)
        
    print("\nArchetype Breakdown:")
    for arch, arch_res in sorted(by_arch.items()):
        a_wins = sum(1 for r in arch_res if r['margin'] > 0)
        a_ties = sum(1 for r in arch_res if r['margin'] == 0)
        a_tot = len(arch_res)
        a_wr = (a_wins + 0.5 * a_ties) / a_tot * 100.0
        a_margin = sum(r['margin'] for r in arch_res) / a_tot
        print(f"  {arch:26s}: {a_wr:5.1f}% ({a_wins}/{a_tot}) | Margin: {a_margin:+,.1f}")
        
    out_file = ROOT / 'scratch' / 'duel_v33_vs_v32_results.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved duel results to {out_file}!")


if __name__ == '__main__':
    main()

