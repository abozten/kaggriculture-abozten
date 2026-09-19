import copy
import json
import time
import os
import sys
from pathlib import Path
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

def run_single_match(job):
    g = get_engine()
    cfg = Attr({'episodeSteps': 720})
    seed = job['seed']
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    cand_seat = job['seat']
    opp_seat = 1 - cand_seat
    
    agent_paths = [job['cand_path'], job['opp_path']] if cand_seat == 0 else [job['opp_path'], job['cand_path']]
    
    unique_id = f"{job['opp_name']}_{seed}_{cand_seat}_{os.getpid()}"
    mods = [
        load_module(agent_paths[0], f"m0_{unique_id}"),
        load_module(agent_paths[1], f"m1_{unique_id}")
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
        'opp_desc': job['opp_desc'],
        'seed': seed,
        'archetype': job['archetype'],
        'seat': cand_seat,
        'cand_money': cand_money,
        'opp_money': opp_money,
        'margin': margin,
        'win': 1 if margin > 0 else (0.5 if margin == 0 else 0)
    }

def main():
    cand_path = str(ROOT / 'submissions' / 'submission_31' / 'main.py')
    
    opponents = [
        ('other_v94', '2,945.7 Public Bot (v9/4)', ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py'),
        ('farming_score_v2', 'Newest Public Post-V50 Bot', ROOT / 'other_people' / 'farming_score_v2' / 'main.py'),
        ('pub_v50', 'V50 Early Yarn Commit', ROOT / 'other_people' / 'v50' / 'main.py'),
        ('s30_main', 'Official Submission 30', ROOT / 'submissions' / 'submission_30' / 'main.py'),
    ]
    
    seeds_file = ROOT / 'scratch' / 'seeds_50.json'
    with open(seeds_file, 'r', encoding='utf-8') as f:
        seeds_data = json.load(f)
    print(f"Loaded {len(seeds_data)} seeds from {seeds_file.name}", flush=True)
    
    out_jsonl = ROOT / 'scratch' / 'duel_50_seeds_results.jsonl'
    completed = set()
    if out_jsonl.exists():
        with open(out_jsonl, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        d = json.loads(line)
                        completed.add((d['opp_name'], d['seed'], d['seat']))
                    except Exception:
                        pass
    print(f"Resuming: found {len(completed)} existing results.", flush=True)
    
    all_jobs = []
    for opp_name, opp_desc, opp_path in opponents:
        for sinfo in seeds_data:
            seed = sinfo['seed']
            archetype = sinfo['archetype']
            for seat in (0, 1):
                if (opp_name, seed, seat) not in completed:
                    all_jobs.append({
                        'cand_path': cand_path,
                        'opp_path': str(opp_path),
                        'opp_name': opp_name,
                        'opp_desc': opp_desc,
                        'seed': seed,
                        'archetype': archetype,
                        'seat': seat
                    })
                    
    print(f"Total jobs to execute: {len(all_jobs)} ({len(all_jobs)//len(opponents) if opponents else 0} per opponent)", flush=True)
    
    if all_jobs:
        workers = min(10, os.cpu_count() or 4)
        print(f"Starting execution on {workers} parallel processes...", flush=True)
        t_start = time.time()
        count = 0
        with open(out_jsonl, 'a', encoding='utf-8') as out_f:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(run_single_match, job) for job in all_jobs]
                for fut in as_completed(futures):
                    res = fut.result()
                    out_f.write(json.dumps(res) + '\n')
                    out_f.flush()
                    count += 1
                    elapsed = time.time() - t_start
                    rem = (len(all_jobs) - count) * (elapsed / count)
                    res_c = 'W' if res['margin'] > 0 else ('L' if res['margin'] < 0 else 'T')
                    if count % 10 == 0 or count == len(all_jobs):
                        print(f"[{count:3d}/{len(all_jobs):3d}] ({res_c}) vs {res['opp_name']:16s} | {res['archetype']:24s} | Margin: {res['margin']:+7.0f} | Rem: {rem:.0f}s", flush=True)

    # Summarize results
    results = []
    with open(out_jsonl, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                results.append(json.loads(line))
                
    by_opp = {}
    for r in results:
        by_opp.setdefault(r['opp_name'], []).append(r)
        
    print("\n" + "="*95, flush=True)
    print(f"{'Opponent':20s} | {'Matches':7s} | {'W-T-L':9s} | {'Win %':7s} | {'Mean V31':9s} | {'Mean Opp':9s} | {'Mean Margin':11s}", flush=True)
    print("-" * 95, flush=True)
    
    for opp_name, opp_desc, _ in opponents:
        m = by_opp.get(opp_name, [])
        if not m: continue
        w = sum(1 for x in m if x['margin'] > 0)
        t = sum(1 for x in m if x['margin'] == 0)
        l = len(m) - w - t
        pts = sum(x['win'] for x in m)
        pct = pts / len(m) * 100
        v31_m = sum(x['cand_money'] for x in m) / len(m)
        opp_m = sum(x['opp_money'] for x in m) / len(m)
        marg = sum(x['margin'] for x in m) / len(m)
        print(f"{opp_name:20s} | {len(m):7d} | {w:2d}-{t:1d}-{l:2d}   | {pct:6.1f}% | ${v31_m:8.0f} | ${opp_m:8.0f} | {marg:+9.1f}", flush=True)
        
    print("="*95, flush=True)
    
    # Archetype breakdown for other_v94 and s30_main
    print("\n=== PERFORMANCE BY TOWN SHOP ARCHETYPE (vs 2,945.7 Bot: other_v94) ===", flush=True)
    v94_m = by_opp.get('other_v94', [])
    by_arch = {}
    for x in v94_m:
        by_arch.setdefault(x['archetype'], []).append(x)
        
    print(f"{'Town Shop Archetype':26s} | {'Matches':7s} | {'W-T-L':9s} | {'Win %':7s} | {'Mean Margin':11s}", flush=True)
    print("-" * 75, flush=True)
    for arch, matches in sorted(by_arch.items()):
        w = sum(1 for x in matches if x['margin'] > 0)
        t = sum(1 for x in matches if x['margin'] == 0)
        l = len(matches) - w - t
        pct = (w + 0.5*t) / len(matches) * 100
        marg = sum(x['margin'] for x in matches) / len(matches)
        print(f"{arch:26s} | {len(matches):7d} | {w:2d}-{t:1d}-{l:2d}   | {pct:6.1f}% | {marg:+9.1f}", flush=True)
        
    print("="*75, flush=True)
    
    print("\n=== PERFORMANCE BY TOWN SHOP ARCHETYPE (vs Official Sub 30: s30_main) ===", flush=True)
    s30_m = by_opp.get('s30_main', [])
    by_arch_s30 = {}
    for x in s30_m:
        by_arch_s30.setdefault(x['archetype'], []).append(x)
        
    print(f"{'Town Shop Archetype':26s} | {'Matches':7s} | {'W-T-L':9s} | {'Win %':7s} | {'Mean Margin':11s}", flush=True)
    print("-" * 75, flush=True)
    for arch, matches in sorted(by_arch_s30.items()):
        w = sum(1 for x in matches if x['margin'] > 0)
        t = sum(1 for x in matches if x['margin'] == 0)
        l = len(matches) - w - t
        pct = (w + 0.5*t) / len(matches) * 100
        marg = sum(x['margin'] for x in matches) / len(matches)
        print(f"{arch:26s} | {len(matches):7d} | {w:2d}-{t:1d}-{l:2d}   | {pct:6.1f}% | {marg:+9.1f}", flush=True)
    print("="*75, flush=True)

if __name__ == '__main__':
    main()

