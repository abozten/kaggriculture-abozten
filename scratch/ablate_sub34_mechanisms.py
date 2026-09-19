"""ablate_sub34_mechanisms.py: Evaluates ablation variants on the two weak cells vs farming_score_v2:
1. Wheat & Egg Dominated
2. Zero-Yarn Dairy-Heavy

Variants:
- Variant A: Baseline Sub 33
- Variant B: Sub 33 + Pump Contention Downscaling
- Variant C: Sub 33 + Deferred Cow
- Variant D: Sub 33 + Both (B + C)
"""
import copy
import json
import time
import os
import sys
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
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

def run_match_worker(job):
    g = get_engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    variant = job['variant']
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    cand_seat = job['seat']
    opp_seat = 1 - cand_seat
    
    unique_id = f"ablate_{variant}_{seed}_{cand_seat}_{os.getpid()}_{time.time_ns()}"
    opp_mod = load_module(job['opp_path'], f"o_{unique_id}")
    
    # Import sub33 candidate module
    cand_mod = load_module(job['cand_path'], f"c_{unique_id}")
    
    # Apply variant patches to cand_mod
    # Variant A: unmodified Sub33
    # Variant B: Pump Contention Downscaling
    # Variant C: Deferred Cow
    # Variant D: Both
    
    # We patch inside cand_mod's namespace
    if variant in ('B', 'D'):
        # Patch pump downscaling:
        # In cand_mod, _sub31_pump computes pump_cap.
        orig_pump = cand_mod._sub31_pump
        def patched_pump(obs, action, adv):
            # Check contention
            step = int(obs['step'])
            seat = int(obs['player'])
            # Run original tracker
            res = orig_pump(obs, action, adv)
            # If a buy was inserted, check if we need to downscale
            market = res.get('market', [])
            for o in market:
                if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT':
                    # Downscale in contentious regimes
                    # In Wheat & Egg against EQ-like rivals, cap buy to 6 (or 10 max)
                    # When town shops have >= 2 wheat shops, rival consumes aggressively
                    town_shops = obs.get('town', {}).get('unlocked_shops', [])
                    w_shops = sum(s in cand_mod._SUB33_WHEAT_SHOPS for s in town_shops)
                    # Downscale cap
                    target_cap = 6 if w_shops >= 2 else 10
                    if int(o[2]) > target_cap:
                        o[2] = target_cap
            return res
        cand_mod._sub31_pump = patched_pump

    if variant in ('C', 'D'):
        # Patch Deferred Cow:
        # In cand_mod.agent, animal decision happens at 264 <= step <= 336.
        # When money < 5500, do not commit to COW immediately; defer until money >= 5500.
        orig_agent = cand_mod.agent
        defer_state = {'pending_cow': False, 'deferred': False}
        
        def patched_agent(obs, config=None):
            step = int(obs['step'])
            seat = int(obs['player'])
            money = float(obs['farms'][seat]['money'])
            st = cand_mod._SUB33_STATE.get(seat, {})
            
            # If pending cow and now money >= 5500 and step <= 552:
            if defer_state['pending_cow'] and not defer_state['deferred'] and money >= 5500.0 and step <= 552:
                # Execute deferred cow commitment
                if hasattr(cand_mod, '_HD2_STATE'):
                    cand_mod._HD2_STATE[seat] = {
                        'mode': 'COW', 'step': step, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}
                    }
                    st['animal_mode'] = 'COW'
                    defer_state['deferred'] = True
                    defer_state['pending_cow'] = False
            
            # Intercept original animal decision in Days 11-14
            if 264 <= step <= 336 and step % 24 == 0 and not st.get('animal_decided', False):
                feat = cand_mod._sub33_features(obs, state=st, step=step)
                mask = np.array([True, money >= 2500, money >= 2500], dtype=bool)
                act = cand_mod._SUB33_NET.predict(feat, 1, mask)
                mode = 'SHEEP' if act == 1 else ('COW' if act == 2 else 'HOLD')
                st['animal_decided'] = True
                
                if mode == 'COW':
                    if money >= 5500.0:
                        st['animal_mode'] = 'COW'
                        if hasattr(cand_mod, '_HD2_STATE'):
                            cand_mod._HD2_STATE[seat] = {'mode': 'COW', 'step': step, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}
                    else:
                        # DEFER! Express intent and wait for liquidity >= 5500
                        st['animal_mode'] = 'DEFER_COW'
                        defer_state['pending_cow'] = True
                elif mode == 'SHEEP':
                    st['animal_mode'] = 'SHEEP'
                    if hasattr(cand_mod, '_HD2_STATE'):
                        cand_mod._HD2_STATE[seat] = {'mode': 'SHEEP', 'step': step, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}
                else:
                    st['animal_mode'] = 'HOLD'
                
                # Already handled animal decision
                result = cand_mod._SUB33_PARENT(obs, config)
                return result
            
            return orig_agent(obs, config)
            
        import numpy as np
        cand_mod.agent = patched_agent

    mods = [cand_mod, opp_mod] if cand_seat == 0 else [opp_mod, cand_mod]
    
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = mods[s].agent(copy.deepcopy(state[s].observation), cfg)
        g['interpreter'](state, env)
        
    cand_money = float(state[0].observation.farms[cand_seat]['money'])
    opp_money = float(state[0].observation.farms[opp_seat]['money'])
    margin = cand_money - opp_money
    
    return {
        'variant': variant,
        'seed': seed,
        'archetype': job['archetype'],
        'seat': cand_seat,
        'cand_money': cand_money,
        'opp_money': opp_money,
        'margin': margin,
        'win': 1.0 if margin > 0 else (0.5 if margin == 0 else 0.0)
    }

def main():
    splits_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(splits_file, 'r', encoding='utf-8') as f:
        splits = json.load(f)
        
    # Get TRAIN + TUNE seeds for the two weak archetypes (disjoint from FINAL!)
    pool = splits['TRAIN'] + splits['TUNE']
    wheat_seeds = [x for x in pool if x['archetype'] == 'Wheat & Egg Dominated']
    dairy_seeds = [x for x in pool if x['archetype'] == 'Zero-Yarn Dairy-Heavy']
    
    print(f"Loaded {len(wheat_seeds)} Wheat & Egg seeds and {len(dairy_seeds)} Zero-Yarn Dairy seeds from TRAIN+TUNE.")
    
    cand_path = str(ROOT / 'submissions' / 'submission_33' / 'main.py')
    opp_path = str(ROOT / 'other_people' / 'farming_score_v2' / 'main.py')
    
    # Build jobs for each variant across both weak archetypes (both seats: 70 x 2 = 140 matches per variant)
    variants = ['A', 'B', 'C', 'D']
    # For speed and precision: test 35 seeds x 2 seats = 70 matches per variant per archetype
    # 70 matches x 2 archetypes = 140 matches per variant
    test_wheat = wheat_seeds[:35]
    test_dairy = dairy_seeds[:35]
    
    workers = min(10, os.cpu_count() or 4)
    
    all_results = {}
    
    for var in variants:
        jobs = []
        for item in test_wheat:
            for seat in (0, 1):
                jobs.append({
                    'variant': var,
                    'seed': item['seed'],
                    'archetype': item['archetype'],
                    'seat': seat,
                    'cand_path': cand_path,
                    'opp_path': opp_path,
                })
        for item in test_dairy:
            for seat in (0, 1):
                jobs.append({
                    'variant': var,
                    'seed': item['seed'],
                    'archetype': item['archetype'],
                    'seat': seat,
                    'cand_path': cand_path,
                    'opp_path': opp_path,
                })
                
        print(f"\nEvaluating Variant {var} ({len(jobs)} matches across both weak cells)...", flush=True)
        t0 = time.time()
        var_res = []
        with ProcessPoolExecutor(max_workers=workers) as pool_exec:
            futures = [pool_exec.submit(run_match_worker, j) for j in jobs]
            for fut in as_completed(futures):
                var_res.append(fut.result())
        t1 = time.time()
        
        # Analyze results by archetype
        by_arch = defaultdict(list)
        for r in var_res:
            by_arch[r['archetype']].append(r)
            
        print(f"Variant {var} Finished in {t1 - t0:.1f}s:")
        for arch, rlist in sorted(by_arch.items()):
            wins = sum(1 for r in rlist if r['margin'] > 0)
            ties = sum(1 for r in rlist if r['margin'] == 0)
            tot = len(rlist)
            wr = (wins + 0.5 * ties) / tot * 100.0
            avg_margin = sum(r['margin'] for r in rlist) / tot
            print(f"  {arch:25s}: {wr:5.1f}% ({wins}/{tot}) | Margin: {avg_margin:+,.1f}")
            
        all_results[var] = var_res
        
    out_file = ROOT / 'scratch' / 'ablation_results.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        # Save summary
        summary = {}
        for var, rlist in all_results.items():
            by_arch = defaultdict(list)
            for r in rlist:
                by_arch[r['archetype']].append(r)
            summary[var] = {}
            for arch, alist in by_arch.items():
                wins = sum(1 for r in alist if r['margin'] > 0)
                tot = len(alist)
                summary[var][arch] = {
                    'win_rate': wins / tot * 100.0,
                    'wins': wins,
                    'total': tot,
                    'mean_margin': sum(r['margin'] for r in alist) / tot
                }
        json.dump(summary, f, indent=2)
    print(f"\nSaved ablation summary to {out_file}!")

if __name__ == '__main__':
    main()

