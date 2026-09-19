"""grpo_trainer_v3.py: Group Relative Policy Optimization (GRPO) training engine for Submission 34.

Features:
- in_dim = 79, 4 factorized heads (Route: 41, Animal: 4, Pump: 5, Horizon: 4)
- Warm-started from Sub 33 weights with prior smoothing & floor on cap 6 & defer_cow
- Hierarchical Cell Sampler:
    * 50% Weak cells (Wheat & Egg Dominated vs fv2, Zero-Yarn Dairy-Heavy vs fv2)
    * 30% Other archetypes vs fv2
    * 20% Rehearsal vs other_v94 and s30_main
- Day-6 state checkpointing (steps 0..143 run once per group)
- Per-decision ratio clipping (eps = 0.20), exact full categorical KL (beta = 0.03)
- Head-balanced advantage normalization
- Exports trained model to scratch/sub34_weights.npz
"""
import copy
import json
import os
import sys
import time
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scratch.features_v3 import (
    extract_features, FEATURE_DIM,
    animal_mask, pump_mask, horizon_mask,
    ANIMAL_HOLD, ANIMAL_SHEEP_NOW, ANIMAL_COW_NOW, ANIMAL_DEFER_COW,
    PUMP_CAPS, HORIZON_STEPS, RivalBehaviorTracker, WHEAT_CONSUMER_SHOPS
)
from scratch.policy_net_v3 import (
    TownPolicyNet, NumpyPolicyInference, MacroDecision,
    HEAD_ROUTE, HEAD_ANIMAL, HEAD_PUMP, HEAD_HORIZON,
    ROUTE_LIST, ROUTE_TO_IDX, IDX_TO_ROUTE
)

# Load engine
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


@dataclass
class RolloutResult:
    seed: int
    archetype: str
    opp_name: str
    seat: int
    decisions: list
    our_score: float
    opp_score: float
    reward: float
    advantage: float = 0.0


def run_group_rollouts(job):
    seed = job['seed']
    archetype = job['archetype']
    opp_name = job['opp_name']
    opp_path = job['opp_path']
    seat = job['seat']
    opp_seat = 1 - seat
    G = job['G']
    policy_weights = job['policy_weights']
    sub32_path = job['sub32_path']
    
    cfg = Attr({'episodeSteps': 720})
    env_base = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state_base = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    ns['_initialize'](state_base, env_base)
    
    unique_id = f"grpo34_{seed}_{seat}_{os.getpid()}_{time.time_ns()}"
    sub32_mod = load_agent(sub32_path, f"sub32_{unique_id}")
    opp_mod = load_agent(opp_path, f"opp_{unique_id}")
    
    mods_base = [sub32_mod, opp_mod] if seat == 0 else [opp_mod, sub32_mod]
    
    # 1. Run deterministic opening from step 0 to step 143 once
    for t in range(144):
        for s in (0, 1):
            obs_s = copy.deepcopy(state_base[s].observation)
            obs_s.step = t
            state_base[s].observation.step = t
            state_base[s].action = mods_base[s].agent(obs_s, cfg)
        ns['interpreter'](state_base, env_base)
        
    # Checkpoint engine and state at step 143
    checkpoint_state = copy.deepcopy(state_base)
    checkpoint_env = copy.deepcopy(env_base)
    
    np_policy = NumpyPolicyInference(policy_weights)
    rollouts = []
    
    # 2. Branch G rollouts from the step-143 snapshot
    for g_idx in range(G):
        state = copy.deepcopy(checkpoint_state)
        env = copy.deepcopy(checkpoint_env)
        
        g_id = f"{unique_id}_g{g_idx}"
        sub_mod = load_agent(sub32_path, f"sub_{g_id}")
        opp_m = load_agent(opp_path, f"opp_{g_id}")
        
        # State tracking for this rollout
        tracker = RivalBehaviorTracker()
        sim_state = {
            'step': 143,
            'route': 100,
            'animal_mode': None,
            'animal_decided': False,
            'cow_pending': False,
            'pump_cap': 22,
            'horizon': 40
        }
        
        decisions = []
        
        # Connect router to sub_mod
        def make_router(st):
            def _router(obs, step, player_state):
                if step >= 144:
                    player_state['route'] = st.get('route', 100)
                    player_state['day6'] = True
                if step >= 648:
                    player_state['route'] = 2
                    player_state['day27'] = True
                return player_state.get('route', 100)
            return _router
        sub_mod._IMPL.chassis.router = make_router(sim_state)
        
        # Connect pump to sub_mod
        orig_pump = sub_mod._sub31_pump
        def make_pump(st, trk):
            def _pump_hook(obs, action, adv):
                step = int(obs['step'])
                res = orig_pump(obs, action, adv)
                if step < 360:
                    return res  # CRITICAL: Preserve opening cash wash
                
                # Update pump cap if set by policy
                cap = st.get('pump_cap', 22)
                market = res.get('market', [])
                for o in market:
                    if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] == 'WHEAT':
                        if int(o[2]) > cap:
                            o[2] = cap
                return res
            return _pump_hook
        sub_mod._sub31_pump = make_pump(sim_state, tracker)
        
        for t in range(144, 719):
            obs_sub = copy.deepcopy(state[seat].observation)
            obs_sub.step = t
            tracker.update(obs_sub, step=t)
            sim_state['step'] = t
            
            # --- Head 0: Route Selection at Step 144 ---
            if t == 144:
                feat = extract_features(obs_sub, state=sim_state, step=t, tracker=tracker)
                mask = np.ones(len(ROUTE_LIST), dtype=bool)
                logits = np_policy.predict_logits(feat, HEAD_ROUTE, mask)
                probs = np.exp(logits - np.max(logits))
                probs /= np.sum(probs)
                sampled_act = int(np.random.choice(len(probs), p=probs))
                old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                
                chosen_route_id = IDX_TO_ROUTE[sampled_act]
                sim_state['route'] = chosen_route_id
                
                decisions.append(MacroDecision(
                    head=HEAD_ROUTE,
                    state_features=feat,
                    sampled_action=sampled_act,
                    executed_action=sampled_act,
                    valid_mask=mask,
                    old_logprob=old_logprob,
                    was_overridden=False
                ))

            # --- Deferred Cow State Machine Check ---
            money = float(obs_sub.farms[seat]['money'])
            if sim_state['cow_pending'] and money >= 5500.0 and t <= 552:
                sim_state['cow_pending'] = False
                sim_state['animal_mode'] = 'COW'
                if hasattr(sub_mod, '_HD2_STATE'):
                    sub_mod._HD2_STATE[seat] = {'mode': 'COW', 'step': t, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}

            # --- Head 1: Animal Commitment (Days 11-14) ---
            if 264 <= t <= 336 and t % 24 == 0 and not sim_state['animal_decided']:
                feat = extract_features(obs_sub, state=sim_state, step=t, tracker=tracker)
                mask = animal_mask(obs_sub, state=sim_state)
                logits = np_policy.predict_logits(feat, HEAD_ANIMAL, mask)
                probs = np.exp(logits - np.max(logits))
                probs /= np.sum(probs)
                sampled_act = int(np.random.choice(len(probs), p=probs))
                old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                
                # Execute animal action
                sim_state['animal_decided'] = True
                if sampled_act == ANIMAL_SHEEP_NOW:
                    sim_state['animal_mode'] = 'SHEEP'
                    if hasattr(sub_mod, '_HD2_STATE'):
                        sub_mod._HD2_STATE[seat] = {'mode': 'SHEEP', 'step': t, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}
                elif sampled_act == ANIMAL_COW_NOW:
                    sim_state['animal_mode'] = 'COW'
                    if hasattr(sub_mod, '_HD2_STATE'):
                        sub_mod._HD2_STATE[seat] = {'mode': 'COW', 'step': t, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}
                elif sampled_act == ANIMAL_DEFER_COW:
                    sim_state['animal_mode'] = 'DEFER_COW'
                    sim_state['cow_pending'] = True
                else:
                    sim_state['animal_mode'] = 'HOLD'
                    
                decisions.append(MacroDecision(
                    head=HEAD_ANIMAL,
                    state_features=feat,
                    sampled_action=sampled_act,
                    executed_action=sampled_act,
                    valid_mask=mask,
                    old_logprob=old_logprob,
                    was_overridden=False
                ))

            # --- Head 2: Wheat Pump (Steps 360-710, step % 4 == 0) ---
            if 360 <= t <= 710 and t % 4 == 0:
                town_shops = list(obs_sub.town.get('unlocked_shops', []) or [])
                wheat_consumers = sum(s in WHEAT_CONSUMER_SHOPS for s in town_shops)
                if wheat_consumers > 0:
                    feat = extract_features(obs_sub, state=sim_state, step=t, tracker=tracker)
                    mask = pump_mask(obs_sub, state=sim_state)
                    logits = np_policy.predict_logits(feat, HEAD_PUMP, mask)
                    probs = np.exp(logits - np.max(logits))
                    probs /= np.sum(probs)
                    sampled_act = int(np.random.choice(len(probs), p=probs))
                    old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                    
                    chosen_pump_cap = PUMP_CAPS[sampled_act]
                    sim_state['pump_cap'] = chosen_pump_cap
                    
                    decisions.append(MacroDecision(
                        head=HEAD_PUMP,
                        state_features=feat,
                        sampled_action=sampled_act,
                        executed_action=sampled_act,
                        valid_mask=mask,
                        old_logprob=old_logprob,
                        was_overridden=False
                    ))

            # --- Head 3: Horizon (Steps 600-710, step % 8 == 0) ---
            if 600 <= t <= 710 and t % 8 == 0:
                feat = extract_features(obs_sub, state=sim_state, step=t, tracker=tracker)
                mask = horizon_mask(obs_sub, step=t)
                logits = np_policy.predict_logits(feat, HEAD_HORIZON, mask)
                probs = np.exp(logits - np.max(logits))
                probs /= np.sum(probs)
                sampled_act = int(np.random.choice(len(probs), p=probs))
                old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                
                chosen_horizon = HORIZON_STEPS[sampled_act]
                sim_state['horizon'] = chosen_horizon
                
                decisions.append(MacroDecision(
                    head=HEAD_HORIZON,
                    state_features=feat,
                    sampled_action=sampled_act,
                    executed_action=sampled_act,
                    valid_mask=mask,
                    old_logprob=old_logprob,
                    was_overridden=False
                ))

            # Step agents in environment
            action = sub_mod.agent(copy.deepcopy(obs_sub), cfg)
            opp_obs = copy.deepcopy(state[opp_seat].observation)
            opp_obs.step = t
            opp_act = opp_m.agent(opp_obs, cfg)
            
            state[seat].observation.step = t
            state[seat].action = action
            state[opp_seat].observation.step = t
            state[opp_seat].action = opp_act
            
            ns['interpreter'](state, env)
            
        our_score = float(state[seat].observation.farms[seat]['money'])
        opp_score = float(state[opp_seat].observation.farms[opp_seat]['money'])
        
        margin_reward = (our_score - opp_score) / max(abs(opp_score), 20_000.0)
        score_bonus = 0.15 * (our_score / 150_000.0)
        reward = float(np.clip(margin_reward + score_bonus, -3.0, 3.0))
        
        rollouts.append(RolloutResult(
            seed=seed,
            archetype=archetype,
            opp_name=opp_name,
            seat=seat,
            decisions=decisions,
            our_score=our_score,
            opp_score=opp_score,
            reward=reward,
        ))
        
    # Group normalization within (seed, opp, seat) group
    rewards = np.array([r.reward for r in rollouts], dtype=np.float32)
    std = float(np.std(rewards))
    mean = float(np.mean(rewards))
    advs = (rewards - mean) / (std + 1e-6) if std >= 1e-4 else (rewards - mean)
    for i, r in enumerate(rollouts):
        r.advantage = float(advs[i])
        
    return rollouts


def train_grpo_v3(num_iterations=8, G=6, batch_groups=8):
    print("=== Submission 34 GRPO Policy Training Engine ===", flush=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Optimizer device: {device}", flush=True)
    
    splits_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(splits_file, 'r', encoding='utf-8') as f:
        splits = json.load(f)
        
    train_pool = splits['TRAIN']
    by_arch = defaultdict(list)
    for item in train_pool:
        by_arch[item['archetype']].append(item)
        
    # Opponent paths
    opp_v94 = ('other_v94', str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py'))
    opp_s30 = ('s30_main', str(ROOT / 'submissions' / 'submission_30' / 'main.py'))
    opp_fv2 = ('farming_score_v2', str(ROOT / 'other_people' / 'farming_score_v2' / 'main.py'))
    sub32_path = str(ROOT / 'submissions' / 'submission_32' / 'main.py')
    
    # 1. Warm-start policy and freeze reference network from Sub33
    sub33_weights = ROOT / 'scratch' / 'sub33_weights.npz'
    print(f"Warm-starting TownPolicyNet from {sub33_weights}...", flush=True)
    
    ref_net = TownPolicyNet.from_sub33(str(sub33_weights)).to(device)
    ref_net.eval()
    for p in ref_net.parameters():
        p.requires_grad = False
        
    policy_net = TownPolicyNet.from_sub33(str(sub33_weights)).to(device)
    optimizer = optim.Adam(policy_net.parameters(), lr=1.5e-4, eps=1e-5)
    
    weak_archetypes = ['Wheat & Egg Dominated', 'Zero-Yarn Dairy-Heavy']
    other_archetypes = [a for a in by_arch.keys() if a not in weak_archetypes]
    
    epsilon = 0.20
    beta_kl = 0.03
    
    for it in range(1, num_iterations + 1):
        t0 = time.time()
        policy_net.eval()
        np_weights = policy_net.export_numpy()
        
        # Build hierarchical jobs:
        # 50% weak cells vs fv2 (4 jobs)
        # 30% other archetypes vs fv2 (2 jobs)
        # 20% rehearsal vs v94/s30 (2 jobs)
        jobs = []
        # 1. 4 jobs on weak cells vs fv2
        for _ in range(4):
            w_arch = np.random.choice(weak_archetypes)
            s_item = by_arch[w_arch][np.random.choice(len(by_arch[w_arch]))]
            seat = int(np.random.choice([0, 1]))
            jobs.append({
                'seed': s_item['seed'],
                'archetype': w_arch,
                'opp_name': opp_fv2[0],
                'opp_path': opp_fv2[1],
                'seat': seat,
                'G': G,
                'policy_weights': np_weights,
                'sub32_path': sub32_path,
            })
            
        # 2. 2 jobs on other archetypes vs fv2
        for _ in range(2):
            o_arch = np.random.choice(other_archetypes)
            s_item = by_arch[o_arch][np.random.choice(len(by_arch[o_arch]))]
            seat = int(np.random.choice([0, 1]))
            jobs.append({
                'seed': s_item['seed'],
                'archetype': o_arch,
                'opp_name': opp_fv2[0],
                'opp_path': opp_fv2[1],
                'seat': seat,
                'G': G,
                'policy_weights': np_weights,
                'sub32_path': sub32_path,
            })
            
        # 3. 2 jobs rehearsal vs v94 and s30
        for opp in [opp_v94, opp_s30]:
            r_arch = np.random.choice(list(by_arch.keys()))
            s_item = by_arch[r_arch][np.random.choice(len(by_arch[r_arch]))]
            seat = int(np.random.choice([0, 1]))
            jobs.append({
                'seed': s_item['seed'],
                'archetype': r_arch,
                'opp_name': opp[0],
                'opp_path': opp[1],
                'seat': seat,
                'G': G,
                'policy_weights': np_weights,
                'sub32_path': sub32_path,
            })
            
        print(f"\nIteration {it}/{num_iterations}: Running {len(jobs)} groups x {G} = {len(jobs)*G} rollouts...", flush=True)
        all_rollouts = []
        with ProcessPoolExecutor(max_workers=min(10, len(jobs))) as executor:
            for group_res in executor.map(run_group_rollouts, jobs):
                all_rollouts.extend(group_res)
                
        t_rollout = time.time()
        
        # Collect decisions by head
        decisions_by_head = defaultdict(list)
        total_decisions = 0
        for r in all_rollouts:
            adv = r.advantage
            for d in r.decisions:
                decisions_by_head[d.head].append((d, adv))
                total_decisions += 1
                
        # Optimization step
        policy_net.train()
        optimizer.zero_grad()
        
        total_loss = torch.tensor(0.0, device=device)
        head_stats = {}
        
        # Balance losses equally across all active heads
        active_heads = [h for h in range(4) if len(decisions_by_head[h]) > 0]
        head_weight = 1.0 / len(active_heads) if active_heads else 1.0
        
        for h in active_heads:
            items = decisions_by_head[h]
            feats = torch.as_tensor(np.stack([d.state_features for d, _ in items]), dtype=torch.float32, device=device)
            actions = torch.as_tensor([d.sampled_action for d, _ in items], dtype=torch.long, device=device)
            masks = torch.as_tensor(np.stack([d.valid_mask for d, _ in items]), dtype=torch.bool, device=device)
            old_logps = torch.as_tensor([d.old_logprob for d, _ in items], dtype=torch.float32, device=device)
            advs = torch.as_tensor([adv for _, adv in items], dtype=torch.float32, device=device)
            
            # Policy logits & probabilities
            cur_logits = policy_net.forward_head(feats, h, masks)
            cur_dist = torch.distributions.Categorical(logits=cur_logits)
            cur_logps = cur_dist.log_prob(actions)
            cur_entropy = cur_dist.entropy().mean()
            
            # Reference logits & exact categorical KL
            with torch.no_grad():
                ref_logits = ref_net.forward_head(feats, h, masks)
                ref_dist = torch.distributions.Categorical(logits=ref_logits)
                kl_div = torch.distributions.kl_divergence(cur_dist, ref_dist).mean()
                
            # Ratio and PPO-clipped surrogate
            ratio = torch.exp(cur_logps - old_logps)
            surr1 = ratio * advs
            surr2 = torch.clamp(ratio, 1.0 - epsilon, 1.0 + epsilon) * advs
            policy_loss = -torch.min(surr1, surr2).mean()
            
            # Head loss
            head_loss = policy_loss + beta_kl * kl_div - 0.005 * cur_entropy
            total_loss = total_loss + head_weight * head_loss
            
            head_stats[h] = {
                'loss': float(policy_loss.item()),
                'kl': float(kl_div.item()),
                'entropy': float(cur_entropy.item()),
                'n': len(items)
            }
            
        total_loss.backward()
        torch.nn.utils.clip_grad_norm_(policy_net.parameters(), 1.0)
        optimizer.step()
        
        t_opt = time.time()
        
        # Summary log
        avg_rew = np.mean([r.reward for r in all_rollouts])
        wr = np.mean([1.0 if r.our_score > r.opp_score else 0.0 for r in all_rollouts]) * 100.0
        print(f"Iter {it:2d} finished in {t_opt - t0:.1f}s (Rollouts: {t_rollout - t0:.1f}s, Opt: {t_opt - t_rollout:.1f}s):", flush=True)
        print(f"  Rollout Win Rate: {wr:5.1f}% | Avg Reward: {avg_rew:+.3f} | Total Decisions: {total_decisions}", flush=True)
        for h, name in [(HEAD_ROUTE, 'Route'), (HEAD_ANIMAL, 'Animal'), (HEAD_PUMP, 'Pump'), (HEAD_HORIZON, 'Horizon')]:
            if h in head_stats:
                st = head_stats[h]
                print(f"    Head {h} ({name:7s}, N={st['n']:3d}): PolicyLoss={st['loss']:+.4f} | KL={st['kl']:.4f} | Entropy={st['entropy']:.3f}", flush=True)
                
        # Checkpoint every iteration
        chk_path = ROOT / 'scratch' / f"grpo34_policy_it{it}.pt"
        torch.save(policy_net.state_dict(), chk_path)
        
    # Save final policy
    final_pt = ROOT / 'scratch' / 'grpo34_policy_final.pt'
    torch.save(policy_net.state_dict(), final_pt)
    print(f"\nSaved final PyTorch policy to {final_pt}!", flush=True)
    
    # Export pure numpy weights
    np_final = policy_net.export_numpy()
    npz_path = ROOT / 'scratch' / 'sub34_weights.npz'
    np.savez_compressed(npz_path, **np_final)
    print(f"Exported pure NumPy weights to {npz_path} ({os.path.getsize(npz_path):,} bytes)!", flush=True)


if __name__ == '__main__':
    train_grpo_v3(num_iterations=8, G=6, batch_groups=8)

