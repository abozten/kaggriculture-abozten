import copy
import json
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import importlib.util

ROOT = Path(__file__).resolve().parents[1]

class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__

def engine():
    path = Path(importlib.util.find_spec('kaggle_environments').origin).parent/'envs/kaggriculture/kaggriculture.py'
    ns = {'__file__':str(path), 'resolve_episode_seed':lambda env:env.info['seed']}
    exec(compile(path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed',''),str(path),'exec'),ns)
    return ns

def load_module(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def run_match(job):
    g = engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    agent_paths = [job['cand_path'], job['opp_path']]
    if job['seat'] == 1:
        agent_paths = [job['opp_path'], job['cand_path']]
    
    mods = [load_module(agent_paths[0], f"m0_{job['cand_name']}_{seed}_{job['seat']}"),
            load_module(agent_paths[1], f"m1_{job['cand_name']}_{seed}_{job['seat']}")]
    
    cand_seat = job['seat']
    opp_seat = 1 - cand_seat
    
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = mods[s].agent(copy.deepcopy(state[s].observation), cfg)
        g['interpreter'](state, env)
        
    cand_money = state[0].observation.farms[cand_seat]['money']
    opp_money = state[0].observation.farms[opp_seat]['money']
    margin = cand_money - opp_money
    return {
        'candidate': job['cand_name'],
        'seed': seed,
        'seat': job['seat'],
        'cand_money': cand_money,
        'opp_money': opp_money,
        'margin': margin,
        'win': 1 if margin > 0 else (0.5 if margin == 0 else 0)
    }

def evaluate_candidate(cand_path, opp_path, cand_name, seeds, workers=4):
    jobs = []
    for s in seeds:
        for seat in (0, 1):
            jobs.append({
                'cand_path': str(cand_path),
                'opp_path': str(opp_path),
                'cand_name': cand_name,
                'seed': s,
                'seat': seat
            })
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_match, j) for j in jobs]
        for f in as_completed(futures):
            res = f.result()
            results.append(res)
            print(f"[{cand_name}] seed {res['seed']} seat {res['seat']}: margin {res['margin']:+.1f}")
    
    wins = sum(1 for r in results if r['margin'] > 0)
    ties = sum(1 for r in results if r['margin'] == 0)
    losses = len(results) - wins - ties
    mean_margin = sum(r['margin'] for r in results) / len(results)
    pts = sum(r['win'] for r in results)
    print(f"=== SUMMARY: {cand_name} ===")
    print(f"Games: {len(results)} | W-T-L: {wins}-{ties}-{losses} | Points: {pts}/{len(results)} | Mean margin: {mean_margin:+.1f}")
    return results

if __name__ == '__main__':
    seeds = [42, 100003, 107922, 41000000]
    cand_path = ROOT / 'submissions' / 'other_v94' / 'main.py'
    opp_path = ROOT / 'submissions' / 'submission_30' / 'main.py'
    evaluate_candidate(cand_path, opp_path, 'other_v94_vs_sub30', seeds)
