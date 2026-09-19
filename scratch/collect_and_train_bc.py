"""collect_and_train_bc.py: Records Sub 32 trajectory decisions across seeds and seats,
tracks decision counts by head, and trains TownPolicyNet with head-balanced cross-entropy
to produce the frozen reference policy pi_ref and initial learner pi_theta.
"""
import copy
import json
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scratch.features_v1 import (
    extract_features, FEATURE_DIM,
    animal_mask, pump_mask, horizon_mask,
    ANIMAL_HOLD, ANIMAL_SHEEP, ANIMAL_COWS
)
from scratch.policy_net import (
    TownPolicyNet, NumpyPolicyInference,
    HEAD_ROUTE, HEAD_ANIMAL, HEAD_PUMP, HEAD_HORIZON,
    ROUTE_LIST, ROUTE_TO_IDX, PUMP_CAPS, HORIZON_STEPS
)

# Engine setup
engine_path = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
ns = {'__file__': str(engine_path), 'resolve_episode_seed': lambda env: env.info['seed']}
code = engine_path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', '')
exec(compile(code, str(engine_path), 'exec'), ns)


class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__


def load_agent(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def closest_pump_action(cap):
    diffs = [abs(c - cap) for c in PUMP_CAPS]
    return int(np.argmin(diffs))


def record_match(job):
    """Runs a single game, recording Sub 32's state features, masks, and chosen actions."""
    seed = job['seed']
    seat = job['seat']
    opp_seat = 1 - seat
    
    cfg = Attr({'episodeSteps': 720})
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    ns['_initialize'](state, env)
    
    unique_id = f"bc_{seed}_{seat}_{os.getpid()}_{time.time_ns()}"
    sub32_mod = load_agent(job['sub32_path'], f"sub32_{unique_id}")
    opp_mod = load_agent(job['opp_path'], f"opp_{unique_id}")
    
    mods = [sub32_mod, opp_mod] if seat == 0 else [opp_mod, sub32_mod]
    
    decisions = []
    animal_decided = False
    
    for t in range(719):
        obs_sub = copy.deepcopy(state[seat].observation)
        obs_sub.step = t
        
        # 1. Route decision at step 144 (Day 6)
        if t == 144:
            feat = extract_features(obs_sub, step=t)
            mask = np.ones(len(ROUTE_LIST), dtype=bool)
            # Query sub32 to see chosen route
            action = mods[seat].agent(copy.deepcopy(obs_sub), cfg)
            # Check internal state of sub32
            # sub32 assigns state['route'] in _router
            route_id = 100
            for name, val in sys.modules.items():
                if f"sub32_{unique_id}" in name and hasattr(val, '_IMPL'):
                    native = val._IMPL.chassis.players.get(seat, {})
                    route_id = native.get('route', 100)
                    break
            act_idx = ROUTE_TO_IDX.get(route_id, ROUTE_TO_IDX.get(100, 0))
            decisions.append({
                'head': HEAD_ROUTE,
                'feat': feat,
                'mask': mask,
                'action': act_idx,
            })
        else:
            action = mods[seat].agent(copy.deepcopy(obs_sub), cfg)
            
        opp_obs = copy.deepcopy(state[opp_seat].observation)
        opp_obs.step = t
        opp_act = mods[opp_seat].agent(opp_obs, cfg)
        
        state[seat].observation.step = t
        state[seat].action = action
        state[opp_seat].observation.step = t
        state[opp_seat].action = opp_act
        
        # 2. Animal decision around days 11-14 (steps 264..336)
        if 264 <= t <= 336 and t % 24 == 0 and not animal_decided:
            money = float(state[seat].observation.farms[seat]['money'])
            if money >= 2500:
                feat = extract_features(obs_sub, step=t)
                mask = animal_mask(obs_sub)
                # Check what sub32 chose (from _HD2_STATE or _CS_STATE)
                animal_mode = ANIMAL_HOLD
                for name, val in sys.modules.items():
                    if f"sub32_{unique_id}" in name and hasattr(val, '_HD2_STATE'):
                        st = val._HD2_STATE.get(seat, {})
                        if st.get('mode') == 'SHEEP':
                            animal_mode = ANIMAL_SHEEP
                        elif st.get('mode') in ('COW', 'COWS'):
                            animal_mode = ANIMAL_COWS
                        break
                if not mask[animal_mode]:
                    animal_mode = ANIMAL_HOLD
                decisions.append({
                    'head': HEAD_ANIMAL,
                    'feat': feat,
                    'mask': mask,
                    'action': animal_mode,
                })
                animal_decided = True

        # 3. Pump decision on steps 360-710, step % 4 == 0
        if 360 <= t <= 710 and t % 4 == 0:
            town_shops = list(state[seat].observation.town.get('unlocked_shops', []) or [])
            wheat_consumers = sum(s in ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP') for s in town_shops)
            if wheat_consumers > 0:
                feat = extract_features(obs_sub, step=t)
                mask = pump_mask(obs_sub)
                # sub32 uses: min(22, max(8, wheat_consumers * 5))
                cap = min(22, max(8, wheat_consumers * 5))
                act_idx = closest_pump_action(cap)
                if not mask[act_idx]:
                    act_idx = 0
                decisions.append({
                    'head': HEAD_PUMP,
                    'feat': feat,
                    'mask': mask,
                    'action': act_idx,
                })

        # 4. Horizon decision on steps 600-710, step % 8 == 0
        if 600 <= t <= 710 and t % 8 == 0:
            feat = extract_features(obs_sub, step=t)
            mask = horizon_mask(obs_sub, step=t)
            act_idx = 3 if t <= 680 else 2  # default 40 steps, or 24 if late
            if not mask[act_idx]:
                act_idx = 0
            decisions.append({
                'head': HEAD_HORIZON,
                'feat': feat,
                'mask': mask,
                'action': act_idx,
            })

        ns['interpreter'](state, env)
        
    return decisions


def main():
    print("=== Phase 2: Behavior Cloning Pretraining ===", flush=True)
    splits_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(splits_file, 'r', encoding='utf-8') as f:
        splits = json.load(f)
        
    train_seeds = [x['seed'] for x in splits['TRAIN']]
    sub32_path = str(ROOT / 'submissions' / 'submission_32' / 'main.py')
    opp_path = str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py')
    
    # Run across 100 seeds x 2 seats = 200 games to collect thousands of decisions
    seeds_to_run = train_seeds[:100]
    jobs = []
    for s in seeds_to_run:
        for seat in (0, 1):
            jobs.append({
                'seed': s,
                'seat': seat,
                'sub32_path': sub32_path,
                'opp_path': opp_path,
            })
            
    print(f"Collecting behavior cloning data across {len(jobs)} games...", flush=True)
    all_decisions = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=10) as executor:
        for res in executor.map(record_match, jobs):
            all_decisions.extend(res)
    t1 = time.time()
    
    # Count decisions by head
    counts = {
        HEAD_ROUTE: sum(1 for d in all_decisions if d['head'] == HEAD_ROUTE),
        HEAD_ANIMAL: sum(1 for d in all_decisions if d['head'] == HEAD_ANIMAL),
        HEAD_PUMP: sum(1 for d in all_decisions if d['head'] == HEAD_PUMP),
        HEAD_HORIZON: sum(1 for d in all_decisions if d['head'] == HEAD_HORIZON),
    }
    print(f"Data collection complete in {t1 - t0:.2f}s:")
    print(f"  Total games: {len(jobs)}")
    print(f"  Total decisions: {len(all_decisions)}")
    print(f"  Route decisions: {counts[HEAD_ROUTE]}")
    print(f"  Animal decisions: {counts[HEAD_ANIMAL]}")
    print(f"  Pump decisions: {counts[HEAD_PUMP]}")
    print(f"  Horizon decisions: {counts[HEAD_HORIZON]}")
    
    # Save raw dataset
    torch.save(all_decisions, ROOT / 'scratch' / 'bc_dataset.pt')
    print("Saved bc_dataset.pt", flush=True)
    
    # Train TownPolicyNet with Head-Balanced Cross-Entropy
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Training TownPolicyNet on device: {device}", flush=True)
    
    net = TownPolicyNet(in_dim=FEATURE_DIM).to(device)
    optimizer = optim.Adam(net.parameters(), lr=1e-3, weight_decay=1e-4)
    
    # Group decisions by head for balanced training
    by_head = {h: [d for d in all_decisions if d['head'] == h] for h in range(4)}
    
    epochs = 40
    batch_size_per_head = 64
    
    net.train()
    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        head_losses = []
        
        # Sample balanced batch from each head
        head_loss_terms = []
        for h in range(4):
            pool = by_head[h]
            if not pool:
                continue
            indices = np.random.choice(len(pool), size=min(batch_size_per_head, len(pool)), replace=False)
            batch = [pool[i] for i in indices]
            
            feats = torch.tensor(np.array([d['feat'] for d in batch]), dtype=torch.float32, device=device)
            masks = torch.tensor(np.array([d['mask'] for d in batch]), dtype=torch.bool, device=device)
            targets = torch.tensor(np.array([d['action'] for d in batch]), dtype=torch.long, device=device)
            
            logits = net.forward_head(feats, h, masks)
            loss_h = F.cross_entropy(logits, targets)
            head_loss_terms.append(loss_h)
            
        loss = torch.stack(head_loss_terms).mean()
        
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        
        if epoch % 5 == 0 or epoch == epochs:
            loss_vals = [f"H{h}:{float(head_loss_terms[h].item()):.4f}" for h in range(len(head_loss_terms))]
            print(f"Epoch {epoch:2d}/{epochs} - Balanced Loss: {loss.item():.4f} ({' '.join(loss_vals)})", flush=True)
            
    # Save trained model weights
    net.eval()
    bc_model_path = ROOT / 'scratch' / 'policy_bc.pt'
    torch.save(net.state_dict(), bc_model_path)
    print(f"Saved trained BC model weights to {bc_model_path}!", flush=True)
    
    # Verify inference accuracy on BC dataset
    correct_by_head = {h: 0 for h in range(4)}
    total_by_head = {h: 0 for h in range(4)}
    with torch.no_grad():
        for d in all_decisions:
            h = d['head']
            feat = torch.tensor(d['feat'], dtype=torch.float32, device=device).unsqueeze(0)
            mask = torch.tensor(d['mask'], dtype=torch.bool, device=device).unsqueeze(0)
            pred = int(torch.argmax(net.forward_head(feat, h, mask), dim=-1).item())
            total_by_head[h] += 1
            if pred == d['action']:
                correct_by_head[h] += 1
                
    for h, name in [(HEAD_ROUTE, 'Route'), (HEAD_ANIMAL, 'Animal'), (HEAD_PUMP, 'Pump'), (HEAD_HORIZON, 'Horizon')]:
        acc = 100.0 * correct_by_head[h] / max(1, total_by_head[h])
        print(f"  Head {h} ({name}) Accuracy: {acc:.1f}% ({correct_by_head[h]}/{total_by_head[h]})")
        

if __name__ == '__main__':
    main()
