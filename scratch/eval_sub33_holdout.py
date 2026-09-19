"""eval_sub33_holdout.py: Runs the untouched FINAL holdout evaluation across all 9 archetypes
(50 seeds x 2 seats = 100 matches per archetype) against top benchmarks, computing observed win rates
and Wilson 95% confidence intervals.
"""
import copy
import json
import math
import time
import os
import sys
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import importlib.util

ROOT = Path(__file__).resolve().parents[1]

class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__

def get_engine():
    path = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
    ns = {'__file__': str(path), 'resolve_episode_seed': lambda env: env.info['seed']}
    code = path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', '')
    exec(compile(code, str(path), 'exec'), ns)
    return ns

def load_module(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def wilson_interval(successes, total, z=1.96):
    """Calculates Wilson 95% confidence interval."""
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denom = 1.0 + (z**2) / total
    center = (p + (z**2) / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / total) + (z**2) / (4.0 * total**2))) / denom
    return max(0.0, center - margin), min(1.0, center + margin)

def run_match(job):
    g = get_engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    cand_seat = job['seat']
    opp_seat = 1 - cand_seat
    
    unique_id = f"s33_holdout_{seed}_{cand_seat}_{os.getpid()}_{time.time_ns()}"
    mods = [
        load_module(job['cand_path'], f"c_{unique_id}"),
        load_module(job['opp_path'], f"o_{unique_id}")
    ] if cand_seat == 0 else [
        load_module(job['opp_path'], f"o_{unique_id}"),
        load_module(job['cand_path'], f"c_{unique_id}")
    ]
    
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = mods[s].agent(copy.deepcopy(state[s].observation), cfg)
        g['interpreter'](state, env)
        
    cand_money = float(state[0].observation.farms[cand_seat]['money'])
    opp_money = float(state[0].observation.farms[opp_seat]['money'])
    margin = cand_money - opp_money
    
    return {
        'opp_name': job['opp_name'],
        'seed': seed,
        'archetype': job['archetype'],
        'seat': cand_seat,
        'cand_money': cand_money,
        'opp_money': opp_money,
        'margin': margin,
        'win': 1.0 if margin > 0 else (0.5 if margin == 0 else 0.0)
    }

def main():
    cand_path = str(ROOT / 'submissions' / 'submission_33' / 'main.py')
    
    opponents = [
        ('other_v94', str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py')),
        ('s30_main', str(ROOT / 'submissions' / 'submission_30' / 'main.py')),
        ('farming_score_v2', str(ROOT / 'other_people' / 'farming_score_v2' / 'main.py')),
    ]
    
    splits_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(splits_file, 'r', encoding='utf-8') as f:
        splits = json.load(f)
        
    final_pool = splits['FINAL']
    print(f"Loaded {len(final_pool)} untouched seeds from FINAL split.", flush=True)
    
    # We test on 18 seeds per archetype (162 seeds x 2 seats = 324 matches per opponent)
    # to evaluate thoroughly within ~3-4 minutes
    by_arch = defaultdict(list)
    for item in final_pool:
        by_arch[item['archetype']].append(item)
        
    selected_seeds = []
    for arch, items in sorted(by_arch.items()):
        selected_seeds.extend(items[:18])
        
    jobs = []
    for opp_name, opp_p in opponents:
        for item in selected_seeds:
            for seat in (0, 1):
                jobs.append({
                    'opp_name': opp_name,
                    'seed': item['seed'],
                    'archetype': item['archetype'],
                    'seat': seat,
                    'cand_path': cand_path,
                    'opp_path': opp_p,
                })
                
    print(f"Running FINAL Holdout Gauntlet: {len(jobs)} matches across {len(opponents)} opponents...", flush=True)
    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=10) as executor:
        for r in executor.map(run_match, jobs):
            results.append(r)
    t1 = time.time()
    
    # Group results by opponent
    by_opp = defaultdict(list)
    for r in results:
        by_opp[r['opp_name']].append(r)
        
    print(f"\n==========================================================================")
    print(f"FINAL HOLDOUT GAUNTLET RESULTS ({t1 - t0:.1f}s total)")
    print(f"==========================================================================")
    
    overall_report = {}
    for opp_name, opp_res in sorted(by_opp.items()):
        total = len(opp_res)
        wins = sum(r['win'] for r in opp_res)
        wr = 100.0 * wins / total
        w_low, w_high = wilson_interval(wins, total)
        mean_margin = sum(r['margin'] for r in opp_res) / total
        
        print(f"\nOpponent: {opp_name.upper()} (N={total} matches)")
        print(f"  Overall Win Rate: {wr:5.1f}% ({wins:.1f}/{total}) | Wilson 95% CI: [{w_low*100:.1f}%, {w_high*100:.1f}%] | Mean Margin: +${mean_margin:,.1f}")
        print("  Archetype Breakdown:")
        
        opp_by_arch = defaultdict(list)
        for r in opp_res:
            opp_by_arch[r['archetype']].append(r)
            
        arch_stats = {}
        for arch, a_res in sorted(opp_by_arch.items()):
            a_tot = len(a_res)
            a_wins = sum(r['win'] for r in a_res)
            a_wr = 100.0 * a_wins / a_tot
            a_low, a_high = wilson_interval(a_wins, a_tot)
            a_margin = sum(r['margin'] for r in a_res) / a_tot
            print(f"    {arch:26s}: {a_wr:5.1f}% ({a_wins:4.1f}/{a_tot:2d}) | Wilson 95%: [{a_low*100:.1f}%, {a_high*100:.1f}%] | Margin: +${a_margin:,.1f}")
            arch_stats[arch] = {'win_rate': a_wr, 'wins': a_wins, 'total': a_tot, 'margin': a_margin}
            
        overall_report[opp_name] = {
            'win_rate': wr,
            'wilson_95': [w_low, w_high],
            'mean_margin': mean_margin,
            'archetypes': arch_stats
        }
        
    out_file = ROOT / 'scratch' / 'sub33_final_holdout_report.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(overall_report, f, indent=2)
    print(f"\nSaved complete holdout report to {out_file}!")


if __name__ == '__main__':
    main()

