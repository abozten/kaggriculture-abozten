import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scratch.duel_v31 import get_engine, load_module, Attr
import copy, types, json
from concurrent.futures import ProcessPoolExecutor, as_completed
import os

ROOT = Path(__file__).resolve().parents[1]

def run_job(job):
    g = get_engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    seat = job['seat']
    route_id = job['route_id']
    
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    code = open(ROOT / 'submissions/submission_31/main.py', 'r', encoding='utf-8').read()
    if route_id is not None:
        target_str = "state['route']=_V92_TABLE.get(shops,state['route'])"
        replacement_str = f"state['route']={route_id}"
        code = code.replace(target_str, replacement_str)
        
    mod = types.ModuleType(f'mod_{route_id}_{seed}_{seat}_{os.getpid()}')
    exec(code, mod.__dict__)
    
    opp_path = ROOT / 'submissions/submission_30/tests/other_v94/main.py'
    m1 = load_module(str(opp_path), f'm1_{route_id}_{seed}_{seat}_{os.getpid()}')
    
    agents = [mod, m1] if seat == 0 else [m1, mod]
    
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = agents[s].agent(copy.deepcopy(state[s].observation), cfg)
        g['interpreter'](state, env)
        
    c0 = state[0].observation.farms[seat]['money']
    c1 = state[0].observation.farms[1 - seat]['money']
    margin = c0 - c1
    return {'seed': seed, 'seat': seat, 'route_id': route_id, 'c0': c0, 'c1': c1, 'margin': margin}

def main():
    test_seeds = [7, 24, 35, 45, 15, 36, 143, 151, 113, 175, 14, 120, 125]
    candidate_routes = [None, 2, 3, 10, 11, 128] # None = default baseline
    
    jobs = []
    for r in candidate_routes:
        for seed in test_seeds:
            for seat in (0, 1):
                jobs.append({'route_id': r, 'seed': seed, 'seat': seat})
                
    print(f"Running {len(jobs)} matches across {len(test_seeds)} seeds for candidate routes {candidate_routes}...")
    workers = min(10, os.cpu_count() or 4)
    results_by_route = {r: [] for r in candidate_routes}
    
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_job, j) for j in jobs]
        for fut in as_completed(futures):
            res = fut.result()
            results_by_route[res['route_id']].append(res)
            
    print("\n=== ROUTE COMPARISON ON THE 13 DEFAULT-105 SEEDS (26 games per route) ===")
    print(f"{'Route ID':15s} | {'W-T-L':9s} | {'Win %':7s} | {'Mean V31':9s} | {'Mean Opp':9s} | {'Mean Margin':11s}")
    print("-" * 75)
    for r in candidate_routes:
        m = results_by_route[r]
        w = sum(1 for x in m if x['margin'] > 0)
        t = sum(1 for x in m if x['margin'] == 0)
        l = len(m) - w - t
        pct = (w + 0.5*t) / len(m) * 100
        avg0 = sum(x['c0'] for x in m) / len(m)
        avg1 = sum(x['c1'] for x in m) / len(m)
        avg_m = sum(x['margin'] for x in m) / len(m)
        name = "Baseline (105)" if r is None else f"Route {r}"
        print(f"{name:15s} | {w:2d}-{t:1d}-{l:2d}   | {pct:6.1f}% | ${avg0:8.0f} | ${avg1:8.0f} | {avg_m:+9.1f}")

if __name__ == '__main__':
    main()

