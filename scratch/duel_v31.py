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
        'category': job['category'],
        'seed': seed,
        'seat': cand_seat,
        'cand_money': cand_money,
        'opp_money': opp_money,
        'margin': margin,
        'win': 1 if margin > 0 else (0.5 if margin == 0 else 0)
    }

def main():
    cand_path = str(ROOT / 'submissions' / 'submission_31' / 'main.py')
    
    opponents = [
        # Top Public Notebooks / Bots
        ('other_v94', 'Public (2945.7 Bot)', ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py'),
        ('farming_score_v2', 'Public (Newest V50+)', ROOT / 'other_people' / 'farming_score_v2' / 'main.py'),
        ('pub_v50', 'Public (V50 Early Yarn)', ROOT / 'other_people' / 'v50' / 'main.py'),
        ('pub_v47', 'Public (V47 Coordination)', ROOT / 'other_people' / 'v47' / 'main.py'),
        ('pub_v38', 'Public (V38 Stronger Margins)', ROOT / 'kaggle_logs' / '_v38' / 'main.py'),
        ('pub_twocoins', 'Public (Two Coins LB 2700)', ROOT / 'kaggle_logs' / '_twocoins' / 'main.py'),
        ('pub_w48', 'Public (W48)', ROOT / 'kaggle_logs' / '_w48' / 'main.py'),
        ('pub_v34', 'Public (V34)', ROOT / 'kaggle_logs' / '_v34' / 'main.py'),
        
        # Sub 30 Subvariants & Baselines
        ('s30_main', 'Sub 30 Official', ROOT / 'submissions' / 'submission_30' / 'main.py'),
        ('s30_release_base', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_release_base' / 'main.py'),
        ('s30_release_r9', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_release_r9' / 'main.py'),
        ('s30_adaptive', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_adaptive' / 'main.py'),
        ('s30_combo', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_combo' / 'main.py'),
        ('s30_courier', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_courier' / 'main.py'),
        ('s30_berries', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_berries' / 'main.py'),
        ('s30_early', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_early' / 'main.py'),
        ('s30_fixed_all', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_fixed_all' / 'main.py'),
        ('s30_fixed_oneegg', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_fixed_oneegg' / 'main.py'),
        ('s30_fixed_order', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_fixed_order' / 'main.py'),
        ('s30_fixed_pump', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_fixed_pump' / 'main.py'),
        ('s30_goose', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_goose' / 'main.py'),
        ('s30_oneegg', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_oneegg' / 'main.py'),
        ('s30_open', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_open' / 'main.py'),
        ('s30_order', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_order' / 'main.py'),
        ('s30_parent', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_parent' / 'main.py'),
        ('s30_pump90', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_pump90' / 'main.py'),
        ('s30_timing', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 's30_timing' / 'main.py'),
        ('cand_refined', 'Sub 30 Variant', ROOT / 'submissions' / 'submission_30' / 'tests' / 'cand_refined' / 'main.py'),
    ]
    
    seeds = [42, 100003, 107922, 41000000]
    out_jsonl = ROOT / 'scratch' / 'duel_v31_results.jsonl'
    
    # Check for existing completed jobs to support resumption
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
    print(f"Loaded {len(completed)} existing results from {out_jsonl.name}", flush=True)
    
    all_jobs = []
    for opp_name, category, opp_path in opponents:
        for seed in seeds:
            for seat in (0, 1):
                if (opp_name, seed, seat) not in completed:
                    all_jobs.append({
                        'cand_path': cand_path,
                        'opp_path': str(opp_path),
                        'opp_name': opp_name,
                        'category': category,
                        'seed': seed,
                        'seat': seat
                    })
                    
    print(f"Total jobs to run: {len(all_jobs)} across {len(opponents)} opponents", flush=True)
    if not all_jobs:
        print("All jobs already completed! Proceeding to summary.", flush=True)
    else:
        workers = min(10, os.cpu_count() or 4)
        print(f"Starting execution with {workers} workers...", flush=True)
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
                    pace = elapsed / count if count else 0
                    rem = (len(all_jobs) - count) * pace
                    res_char = 'W' if res['margin'] > 0 else ('L' if res['margin'] < 0 else 'T')
                    print(f"[{count:3d}/{len(all_jobs):3d}] ({res_char}) vs {res['opp_name']:18s} | Seed {res['seed']} Seat {res['seat']} | Margin: {res['margin']:+8.0f} (v31: {res['cand_money']:.0f} vs opp: {res['opp_money']:.0f}) | Rem: {rem:.0f}s", flush=True)
                    
    # Generate complete summary
    all_results = []
    with open(out_jsonl, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                all_results.append(json.loads(line))
                
    by_opp = {}
    for r in all_results:
        by_opp.setdefault(r['opp_name'], []).append(r)
        
    print("\n" + "="*85, flush=True)
    print(f"{'Opponent':22s} | {'Category':24s} | {'W-T-L':9s} | {'Win %':7s} | {'Mean V31':9s} | {'Mean Opp':9s} | {'Mean Margin':11s}", flush=True)
    print("-" * 85, flush=True)
    
    cat_summary = {}
    
    for opp_name, category, _ in opponents:
        matches = by_opp.get(opp_name, [])
        if not matches:
            continue
        wins = sum(1 for m in matches if m['margin'] > 0)
        ties = sum(1 for m in matches if m['margin'] == 0)
        losses = len(matches) - wins - ties
        pts = sum(m['win'] for m in matches)
        pct = (pts / len(matches)) * 100.0 if matches else 0.0
        cand_avg = sum(m['cand_money'] for m in matches) / len(matches)
        opp_avg = sum(m['opp_money'] for m in matches) / len(matches)
        mean_margin = sum(m['margin'] for m in matches) / len(matches)
        
        wtl_str = f"{wins}-{ties}-{losses}"
        print(f"{opp_name:22s} | {category:24s} | {wtl_str:9s} | {pct:6.1f}% | ${cand_avg:8.0f} | ${opp_avg:8.0f} | {mean_margin:+9.0f}", flush=True)
        
        cat_summary.setdefault(category, {'wins': 0, 'ties': 0, 'losses': 0, 'total': 0, 'margin': 0.0})
        cat_summary[category]['wins'] += wins
        cat_summary[category]['ties'] += ties
        cat_summary[category]['losses'] += losses
        cat_summary[category]['total'] += len(matches)
        cat_summary[category]['margin'] += sum(m['margin'] for m in matches)
        
    print("="*85, flush=True)
    print("\n=== CATEGORY ROLLUP ===", flush=True)
    for cat, stats in cat_summary.items():
        total = stats['total']
        pct = (stats['wins'] + 0.5 * stats['ties']) / total * 100.0 if total else 0.0
        avg_marg = stats['margin'] / total if total else 0.0
        print(f"{cat:25s}: {stats['wins']}-{stats['ties']}-{stats['losses']} ({pct:.1f}% pts) | Mean margin: {avg_marg:+8.1f}", flush=True)
    print("="*85, flush=True)

if __name__ == '__main__':
    main()

