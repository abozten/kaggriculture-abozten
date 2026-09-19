import json
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import os, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scratch.duel_v31 import run_single_match

ROOT = Path(__file__).resolve().parents[1]

def main():
    seeds_file = ROOT / 'scratch' / 'seeds_50.json'
    with open(seeds_file, 'r', encoding='utf-8') as f:
        seeds_data = json.load(f)
        
    cand_path = str(ROOT / 'submissions' / 'submission_32' / 'main.py')
    opp_path = str(ROOT / 'submissions' / 'submission_31' / 'main.py')
    
    jobs = []
    for sinfo in seeds_data:
        seed = sinfo['seed']
        arch = sinfo['archetype']
        for seat in (0, 1):
            jobs.append({
                'cand_path': cand_path,
                'opp_path': opp_path,
                'opp_name': 'v31_old',
                'category': arch,
                'archetype': arch,
                'seed': seed,
                'seat': seat  # seat 0 = v32 in seat 0; seat 1 = v32 in seat 1
            })
            
    print(f"Dueling V32 (new) vs V31 (old) across 100 matches (50 seeds, both seats)...")
    t0 = time.time()
    results = []
    workers = min(10, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_single_match, j) for j in jobs]
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            
    # In results, cand = V32, opp = V31
    v32_wins = sum(1 for r in results if r['margin'] > 0)
    ties = sum(1 for r in results if r['margin'] == 0)
    v31_wins = sum(1 for r in results if r['margin'] < 0)
    mean_margin = sum(r['margin'] for r in results) / len(results)
    
    print("\n" + "="*80)
    print(f"HEAD-TO-HEAD: V32 (Candidate) vs V31 (Opponent)")
    print(f"Total Matches : {len(results)}")
    print(f"V32 Wins      : {v32_wins}")
    print(f"Ties          : {ties}")
    print(f"V31 Wins      : {v31_wins}")
    print(f"V32 Win Rate  : {v32_wins / len(results) * 100:.1f}%")
    print(f"Mean Margin   : {mean_margin:+.1f} (V32 - V31)")
    print(f"Avg Score V32 : ${sum(r['cand_money'] for r in results)/len(results):.0f}")
    print(f"Avg Score V31 : ${sum(r['opp_money'] for r in results)/len(results):.0f}")
    print("="*80)
    
    # Check by town shop archetype
    by_arch = {}
    for r in results:
        by_arch.setdefault(r['category'], []).append(r)
    print("\nBreakdown by Town Shop Archetype (V32 vs V31):")
    for arch, m in sorted(by_arch.items()):
        w = sum(1 for x in m if x['margin'] > 0)
        t = sum(1 for x in m if x['margin'] == 0)
        l = sum(1 for x in m if x['margin'] < 0)
        avg_m = sum(x['margin'] for x in m) / len(m)
        print(f"  {arch:26s} | V32: {w:2d}W - {t:1d}T - {l:2d}L | Margin: {avg_m:+7.1f}")
        
    out_path = ROOT / 'scratch' / 'duel_v31_vs_v32_results.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

if __name__ == '__main__':
    main()

