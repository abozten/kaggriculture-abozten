"""grpo_trainer.py: Group Relative Policy Optimization (GRPO) training engine
with Day-6 state checkpoint cloning, per-decision ratio clipping, exact full categorical KL,
strict (seed, opp, seat) group normalization, minimax archetype weighting, and per-head balanced loss.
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

from scratch.features_v1 import (
    extract_features, FEATURE_DIM,
    animal_mask, pump_mask, horizon_mask,
    ANIMAL_HOLD, ANIMAL_SHEEP, ANIMAL_COWS
)
from scratch.policy_net import (
    TownPolicyNet, NumpyPolicyInference, MacroDecision,
    HEAD_ROUTE, HEAD_ANIMAL, HEAD_PUMP, HEAD_HORIZON,
    ROUTE_LIST, ROUTE_TO_IDX, IDX_TO_ROUTE, PUMP_CAPS, HORIZON_STEPS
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
    """Executes a group of G rollouts starting from step 0 (with step-143 checkpoint caching)
    for a fixed (seed, opponent, seat).
    """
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
    
    unique_id = f"grpo_{seed}_{seat}_{os.getpid()}_{time.time_ns()}"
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
    
    # Pre-instantiate pure-numpy policy inference (<0.05ms)
    np_policy = NumpyPolicyInference(policy_weights)
    
    rollouts = []
    
    # 2. Branch G rollouts from the step-143 snapshot
    for g_idx in range(G):
        state = copy.deepcopy(checkpoint_state)
        env = copy.deepcopy(checkpoint_env)
        
        # New fresh instances for the remainder of the game
        g_id = f"{unique_id}_g{g_idx}"
        sub_mod = load_agent(sub32_path, f"sub_{g_id}")
        opp_m = load_agent(opp_path, f"opp_{g_id}")
        mods = [sub_mod, opp_m] if seat == 0 else [opp_m, sub_mod]
        
        decisions = []
        animal_decided = False
        chosen_route_id = None
        chosen_pump_cap = 22
        chosen_horizon = 40
        
        for t in range(144, 719):
            obs_sub = copy.deepcopy(state[seat].observation)
            obs_sub.step = t
            
            # --- Head 0: Route Selection at Step 144 ---
            if t == 144:
                feat = extract_features(obs_sub, step=t)
                mask = np.ones(len(ROUTE_LIST), dtype=bool)
                logits = np_policy.predict_logits(feat, HEAD_ROUTE, mask)
                probs = np.exp(logits - np.max(logits))
                probs /= np.sum(probs)
                sampled_act = int(np.random.choice(len(probs), p=probs))
                old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                
                chosen_route_id = IDX_TO_ROUTE[sampled_act]
                
                # Execute into sub32 chassis
                for name, val in sys.modules.items():
                    if f"sub_{g_id}" in name and hasattr(val, '_IMPL'):
                        p = val._IMPL.chassis.players.get(seat)
                        if p:
                            p['route'] = chosen_route_id
                        break
                        
                decisions.append(MacroDecision(
                    head=HEAD_ROUTE,
                    state_features=feat,
                    sampled_action=sampled_act,
                    executed_action=sampled_act,
                    valid_mask=mask,
                    old_logprob=old_logprob,
                    was_overridden=False
                ))

            # --- Head 1: Animal Commitment (Days 11-14) ---
            if 264 <= t <= 336 and t % 24 == 0 and not animal_decided:
                money = float(obs_sub.farms[seat]['money'])
                if money >= 2500:
                    feat = extract_features(obs_sub, step=t)
                    mask = animal_mask(obs_sub)
                    logits = np_policy.predict_logits(feat, HEAD_ANIMAL, mask)
                    probs = np.exp(logits - np.max(logits))
                    probs /= np.sum(probs)
                    sampled_act = int(np.random.choice(len(probs), p=probs))
                    old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                    
                    # Apply to sub32 state
                    mode_str = 'SHEEP' if sampled_act == ANIMAL_SHEEP else ('COW' if sampled_act == ANIMAL_COWS else 'HOLD')
                    for name, val in sys.modules.items():
                        if f"sub_{g_id}" in name and hasattr(val, '_HD2_STATE'):
                            val._HD2_STATE[seat] = {'mode': mode_str, 'step': t, 'decided': True, 'inv': {}, 'pending': [], 'sites': {}}
                            break
                            
                    decisions.append(MacroDecision(
                        head=HEAD_ANIMAL,
                        state_features=feat,
                        sampled_action=sampled_act,
                        executed_action=sampled_act,
                        valid_mask=mask,
                        old_logprob=old_logprob,
                        was_overridden=False
                    ))
                    animal_decided = True

            # --- Head 2: Wheat Pump (Steps 360-710, step % 4 == 0) ---
            if 360 <= t <= 710 and t % 4 == 0:
                town_shops = list(obs_sub.town.get('unlocked_shops', []) or [])
                wheat_consumers = sum(s in ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP') for s in town_shops)
                if wheat_consumers > 0:
                    feat = extract_features(obs_sub, step=t)
                    mask = pump_mask(obs_sub)
                    logits = np_policy.predict_logits(feat, HEAD_PUMP, mask)
                    probs = np.exp(logits - np.max(logits))
                    probs /= np.sum(probs)
                    sampled_act = int(np.random.choice(len(probs), p=probs))
                    old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                    
                    chosen_pump_cap = PUMP_CAPS[sampled_act]
                    
                    decisions.append(MacroDecision(
                        head=HEAD_PUMP,
                        state_features=feat,
                        sampled_action=sampled_act,
                        executed_action=sampled_act,
                        valid_mask=mask,
                        old_logprob=old_logprob,
                        was_overridden=False
                    ))

            # Query our sub32 agent
            action = mods[seat].agent(copy.deepcopy(obs_sub), cfg)
            
            # Query opponent agent
            opp_obs = copy.deepcopy(state[opp_seat].observation)
            opp_obs.step = t
            opp_act = mods[opp_seat].agent(opp_obs, cfg)
            
            state[seat].observation.step = t
            state[seat].action = action
            state[opp_seat].observation.step = t
            state[opp_seat].action = opp_act
            
            # --- Head 3: Horizon (Steps 600-710, step % 8 == 0) ---
            if 600 <= t <= 710 and t % 8 == 0:
                feat = extract_features(obs_sub, step=t)
                mask = horizon_mask(obs_sub, step=t)
                logits = np_policy.predict_logits(feat, HEAD_HORIZON, mask)
                probs = np.exp(logits - np.max(logits))
                probs /= np.sum(probs)
                sampled_act = int(np.random.choice(len(probs), p=probs))
                old_logprob = float(np.log(max(1e-12, probs[sampled_act])))
                
                chosen_horizon = HORIZON_STEPS[sampled_act]
                
                decisions.append(MacroDecision(
                    head=HEAD_HORIZON,
                    state_features=feat,
                    sampled_action=sampled_act,
                    executed_action=sampled_act,
                    valid_mask=mask,
                    old_logprob=old_logprob,
                    was_overridden=False
                ))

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
        
    # Strict group advantage normalization for this (seed, opponent, seat) group
    rewards = np.array([r.reward for r in rollouts], dtype=np.float32)
    std = float(np.std(rewards))
    mean = float(np.mean(rewards))
    advs = (rewards - mean) / (std + 1e-6) if std >= 1e-4 else (rewards - mean)
    for i, r in enumerate(rollouts):
        r.advantage = float(advs[i])
        
    return rollouts


def train_grpo_iterations(num_iterations=8, G=8, batch_groups=6):
    """Main GRPO training loop."""
    print("=== Phase 3: Factorized GRPO Training Engine ===", flush=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Running GRPO optimizer on: {device}", flush=True)
    
    splits_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(splits_file, 'r', encoding='utf-8') as f:
        splits = json.load(f)
        
    train_pool = splits['TRAIN']
    by_arch = defaultdict(list)
    for item in train_pool:
        by_arch[item['archetype']].append(item)
        
    archetypes = list(by_arch.keys())
    
    # Benchmarks
    opponents = [
        ('other_v94', str(ROOT / 'submissions' / 'submission_30' / 'tests' / 'other_v94' / 'main.py')),
        ('s30_main', str(ROOT / 'submissions' / 'submission_30' / 'main.py')),
        ('farming_score_v2', str(ROOT / 'other_people' / 'farming_score_v2' / 'main.py')),
    ]
    sub32_path = str(ROOT / 'submissions' / 'submission_32' / 'main.py')
    
    # 1. Initialize policy and freeze reference model from BC
    bc_path = ROOT / 'scratch' / 'policy_bc.pt'
    print(f"Loading reference policy pi_ref from {bc_path}...", flush=True)
    
    ref_net = TownPolicyNet(in_dim=FEATURE_DIM).to(device)
    ref_net.load_state_dict(torch.load(bc_path, map_location=device, weights_only=True))
    ref_net.eval()
    for p in ref_net.parameters():
        p.requires_grad = False
        
    policy_net = TownPolicyNet(in_dim=FEATURE_DIM).to(device)
    policy_net.load_state_dict(torch.load(bc_path, map_location=device, weights_only=True))
    
    optimizer = optim.Adam(policy_net.parameters(), lr=3e-4, eps=1e-5)
    
    # Baseline win rates per archetype across opponents (initialized at 0.80)
    # worst_wr[a] = min(wr[a, opp])
    worst_wr = {a: 0.80 for a in archetypes}
    
    epsilon = 0.20
    beta_kl = 0.01
    
    for it in range(1, num_iterations + 1):
        t0 = time.time()
        
        # Minimax adaptive archetype weights: w_a = exp(2.5 * (0.80 - worst_wr[a]))
        arch_weights = np.array([np.exp(2.5 * (0.80 - worst_wr[a])) for a in archetypes], dtype=np.float64)
        arch_probs = arch_weights / np.sum(arch_weights)
        
        # Entropy decay: 0.02 -> 0.003
        alpha_entropy = max(0.003, 0.02 - (it - 1) * (0.02 - 0.003) / max(1, num_iterations - 1))
        
        # Export current policy weights to NumPy for rollout workers
        policy_net.eval()
        np_weights = policy_net.export_numpy()
        
        # Sample batch_groups (seed, opponent, seat)
        jobs = []
        for _ in range(batch_groups):
            chosen_arch = np.random.choice(archetypes, p=arch_probs)
            seed_item = by_arch[chosen_arch][np.random.choice(len(by_arch[chosen_arch]))]
            opp_name, opp_p = opponents[np.random.choice(len(opponents))]
            seat = int(np.random.choice([0, 1]))
            
            jobs.append({
                'seed': seed_item['seed'],
                'archetype': chosen_arch,
                'opp_name': opp_name,
                'opp_path': opp_p,
                'seat': seat,
                'G': G,
                'policy_weights': np_weights,
                'sub32_path': sub32_path,
            })
            
        print(f"\nIteration {it}/{num_iterations}: Running {len(jobs)} groups x {G} = {len(jobs)*G} rollouts...", flush=True)
        all_rollouts = []
        with ProcessPoolExecutor(max_workers=min(10, len(jobs))) as executor:
            for group_rollouts in executor.map(run_group_rollouts, jobs):
                all_rollouts.extend(group_rollouts)
                
        t_rollout = time.time()
        
        # Collect decisions grouped by head, excluding overridden decisions
        decisions_by_head = defaultdict(list)
        n_overridden = 0
        total_decisions = 0
        
        for r in all_rollouts:
            adv = r.advantage
            for d in r.decisions:
                total_decisions += 1
                if d.was_overridden:
                    n_overridden += 1
                    continue
                decisions_by_head[d.head].append((d, adv))
                
        # Optimization Step on RTX 5070 GPU
        policy_net.train()
        head_losses = []
        head_stats = {}
        
        for h in range(4):
            items = decisions_by_head[h]
            if not items:
                continue
                
            feats = torch.tensor(np.array([item[0].state_features for item in items]), dtype=torch.float32, device=device)
            masks = torch.tensor(np.array([item[0].valid_mask for item in items]), dtype=torch.bool, device=device)
            actions = torch.tensor(np.array([item[0].sampled_action for item in items]), dtype=torch.long, device=device)
            old_logps = torch.tensor(np.array([item[0].old_logprob for item in items]), dtype=torch.float32, device=device)
            advs = torch.tensor(np.array([item[1] for item in items]), dtype=torch.float32, device=device)
            
            # Current policy evaluation
            cur_logits = policy_net.forward_head(feats, h, masks)
            cur_dist = torch.distributions.Categorical(logits=cur_logits)
            new_logps = cur_dist.log_prob(actions)
            entropy = cur_dist.entropy().mean()
            
            # Reference policy evaluation under no_grad for exact full Categorical KL
            with torch.no_grad():
                ref_logits = ref_net.forward_head(feats, h, masks)
                ref_dist = torch.distributions.Categorical(logits=ref_logits)
            kl = torch.distributions.kl_divergence(cur_dist, ref_dist).mean()
            
            # Clipped surrogate objective
            ratio = torch.exp(new_logps - old_logps)
            surr1 = ratio * advs
            surr2 = torch.clamp(ratio, 1.0 - epsilon, 1.0 + epsilon) * advs
            policy_loss = -torch.min(surr1, surr2).mean()
            
            # Head loss
            head_loss = policy_loss + beta_kl * kl - alpha_entropy * entropy
            head_losses.append(head_loss)
            head_stats[h] = {
                'loss': float(head_loss.item()),
                'kl': float(kl.item()),
                'entropy': float(entropy.item()),
                'count': len(items)
            }
            
        if head_losses:
            total_loss = torch.stack(head_losses).mean()
            optimizer.zero_grad()
            total_loss.backward()
            nn.utils.clip_grad_norm_(policy_net.parameters(), max_norm=0.5)
            optimizer.step()
        else:
            total_loss = torch.tensor(0.0)
            
        t_opt = time.time()
        
        # Summary statistics
        mean_score = np.mean([r.our_score for r in all_rollouts])
        mean_opp = np.mean([r.opp_score for r in all_rollouts])
        win_rate = np.mean([1.0 if r.our_score > r.opp_score else (0.5 if r.our_score == r.opp_score else 0.0) for r in all_rollouts])
        
        # Update worst win rates
        for r in all_rollouts:
            win = 1.0 if r.our_score > r.opp_score else (0.5 if r.our_score == r.opp_score else 0.0)
            worst_wr[r.archetype] = 0.9 * worst_wr[r.archetype] + 0.1 * win
            
        print(f"Iteration {it} Results ({t_opt - t0:.1f}s, rollouts={t_rollout-t0:.1f}s):")
        print(f"  Rollout Win Rate: {win_rate*100:.1f}% | Our Score: ${mean_score:,.0f} | Opp Score: ${mean_opp:,.0f}")
        print(f"  Balanced Loss: {total_loss.item():.4f} | Overridden Decisions: {n_overridden}/{total_decisions} ({(n_overridden/max(1,total_decisions))*100:.2f}%)")
        for h, name in [(0, 'Route'), (1, 'Animal'), (2, 'Pump'), (3, 'Horizon')]:
            if h in head_stats:
                st = head_stats[h]
                print(f"    Head {h} ({name:7s}): N={st['count']:4d} | Loss={st['loss']:.4f} | KL={st['kl']:.4f} | Entropy={st['entropy']:.4f}")
                
        # Save checkpoint each iteration
        ckpt_path = ROOT / 'scratch' / f'grpo_policy_it{it}.pt'
        torch.save(policy_net.state_dict(), ckpt_path)
        
    final_path = ROOT / 'scratch' / 'grpo_policy_final.pt'
    torch.save(policy_net.state_dict(), final_path)
    print(f"\nGRPO Training successfully finished! Final policy saved to {final_path}")


if __name__ == '__main__':
    train_grpo_iterations(num_iterations=8, G=8, batch_groups=6)

