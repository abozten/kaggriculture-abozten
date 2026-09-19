"""eval_sub33_regression.py: Runs 100 matches (50 seeds x 2 seats) of Submission 33 vs other_v94.
"""
import copy
import json
import time
import os
import sys
from pathlib import Path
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

def run_match(job):
    g = get_engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    cand_seat = job['seat']
    opp_seat = 1 - cand_seat
    
    unique_id = f"s33_eval_{seed}_{cand_seat}_{os.getpid()}_{time.time_ns()}"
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
    opp_path = str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py')
    
    seeds_file = ROOT / 'scratch' / 'seeds_50.json'
    with open(seeds_file, 'r', encoding='utf-8') as f:
        seeds_data = json.load(f)
        
    jobs = []
    for item in seeds_data:
        for seat in (0, 1):
            jobs.append({
                'seed': item['seed'],
                'archetype': item['archetype'],
                'seat': seat,
                'cand_path': cand_path,
                'opp_path': opp_path,
            })
            
    print(f"Running Sub 33 Regression Gate: {len(jobs)} matches vs other_v94...", flush=True)
    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=10) as executor:
        for r in executor.map(run_match, jobs):
            results.append(r)
    t1 = time.time()
    
    wins = sum(r['win'] for r in results)
    wr = 100.0 * wins / len(results)
    mean_margin = sum(r['margin'] for r in results) / len(results)
    mean_our = sum(r['cand_money'] for r in results) / len(results)
    mean_opp = sum(r['opp_money'] for r in results) / len(results)
    
    print(f"\nSub 33 Regression Gate Results ({t1 - t0:.1f}s):")
    print(f"  Overall Win Rate: {wr:.1f}% ({wins}/{len(results)})")
    print(f"  Mean Margin: +${mean_margin:,.1f}")
    print(f"  Mean Score: Sub33 ${mean_our:,.1f} vs other_v94 ${mean_opp:,.1f}")
    
    # Archetype breakdown
    from collections import defaultdict
    by_arch = defaultdict(list)
    for r in results:
        by_arch[r['archetype']].append(r)
        
    print("\nArchetype Breakdown:")
    for arch, arch_res in sorted(by_arch.items()):
        a_wins = sum(r['win'] for r in arch_res)
        a_wr = 100.0 * a_wins / len(arch_res)
        a_margin = sum(r['margin'] for r in arch_res) / len(arch_res)
        print(f"  {arch:26s}: {a_wr:5.1f}% ({a_wins:4.1f}/{len(arch_res):2d}) | Mean Margin: +${a_margin:,.1f}")
        
    out_file = ROOT / 'scratch' / 'sub33_regression_results.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved regression results to {out_file}!")


if __name__ == '__main__':
    main()

