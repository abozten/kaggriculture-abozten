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
        
    cand_path = str(ROOT / 'submissions' / 'submission_31' / 'main.py')
    opp_path = str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py')
    
    jobs = []
    for sinfo in seeds_data:
        seed = sinfo['seed']
        arch = sinfo['archetype']
        for seat in (0, 1):
            jobs.append({
                'cand_path': cand_path,
                'opp_path': opp_path,
                'opp_name': 'other_v94',
                'category': arch,
                'archetype': arch,
                'seed': seed,
                'seat': seat
            })
            
    print(f"Running 100 matches vs other_v94 across 50 diverse seeds...")
    t0 = time.time()
    results = []
    workers = min(10, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_single_match, j) for j in jobs]
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            
    wins = sum(1 for r in results if r['margin'] > 0)
    ties = sum(1 for r in results if r['margin'] == 0)
    losses = len(results) - wins - ties
    mean_margin = sum(r['margin'] for r in results) / len(results)
    
    print(f"Completed in {time.time()-t0:.1f}s")
    print(f"W-T-L: {wins}-{ties}-{losses} ({wins/len(results)*100:.1f}% Win Rate) | Mean margin: {mean_margin:+.1f}")
    
    # Check by archetype
    by_arch = {}
    for r in results:
        by_arch.setdefault(r['category'], []).append(r)
    print("\nBy Town Shop Archetype:")
    for arch, m in sorted(by_arch.items()):
        w = sum(1 for x in m if x['margin'] > 0)
        l = sum(1 for x in m if x['margin'] < 0)
        avg_m = sum(x['margin'] for x in m) / len(m)
        print(f"  {arch:26s} | {w:2d}-{len(m)-w-l:1d}-{l:2d} ({w/len(m)*100:.0f}%) | {avg_m:+7.1f}")

if __name__ == '__main__':
    main()

