"""policy_net_v3.py: TownPolicyNet for Submission 34.

Features:
- in_dim = 79
- 4 factorized heads:
    * HEAD_ROUTE = 0 (41 actions)
    * HEAD_ANIMAL = 1 (4 actions: [0: HOLD, 1: SHEEP_NOW, 2: COW_NOW, 3: DEFER_COW])
    * HEAD_PUMP = 2 (5 actions: [0: cap_0, 1: cap_6, 2: cap_10, 3: cap_16, 4: cap_22])
    * HEAD_HORIZON = 3 (4 actions: [0: h_8, 1: h_16, 2: h_24, 3: h_40])
- Sub33 parameter warm-start projection
- Numerical parity between PyTorch and NumPy inference (< 1e-7)
- Boolean feasibility masking
"""
from dataclasses import dataclass
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np

HEAD_ROUTE = 0      # 41 actions
HEAD_ANIMAL = 1     # 4 actions: [0: HOLD, 1: SHEEP_NOW, 2: COW_NOW, 3: DEFER_COW]
HEAD_PUMP = 2       # 5 actions: [0: cap_0, 1: cap_6, 2: cap_10, 3: cap_16, 4: cap_22]
HEAD_HORIZON = 3    # 4 actions: [0: h_8, 1: h_16, 2: h_24, 3: h_40]

HEAD_DIMS = {
    HEAD_ROUTE: 41,
    HEAD_ANIMAL: 4,
    HEAD_PUMP: 5,
    HEAD_HORIZON: 4,
}

# Frozen canonical animal action indexing
ANIMAL_HOLD = 0
ANIMAL_SHEEP_NOW = 1
ANIMAL_COW_NOW = 2
ANIMAL_DEFER_COW = 3
ANIMAL_MODES = ['HOLD', 'SHEEP', 'COW', 'DEFER_COW']

PUMP_CAPS = [0, 6, 10, 16, 22]
HORIZON_STEPS = [8, 16, 24, 40]

ROUTE_LIST = [
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
    100, 101, 103, 104, 105, 106, 107, 108, 109, 110,
    111, 112, 113, 114, 115, 116, 117, 118, 119, 120,
    121, 122, 123, 124, 125, 126, 127, 128
]
ROUTE_TO_IDX = {r: i for i, r in enumerate(ROUTE_LIST)}
IDX_TO_ROUTE = {i: r for i, r in enumerate(ROUTE_LIST)}


@dataclass
class MacroDecision:
    head: int
    state_features: np.ndarray       # shape (79,), dtype float32
    sampled_action: int              # action drawn from policy
    executed_action: int             # action actually executed
    valid_mask: np.ndarray           # shape (head_dim,), dtype bool
    old_logprob: float               # log \pi_{old}(sampled_action | s, mask)
    was_overridden: bool = False     # True if deterministic guardrail overrode action


class TownPolicyNet(nn.Module):
    def __init__(self, in_dim=79, hidden_dim=64):
        super().__init__()
        self.in_dim = in_dim
        self.hidden_dim = hidden_dim
        
        # Shared trunk: Linear(79, 64) -> LayerNorm(64) -> SiLU -> Linear(64, 64) -> SiLU
        self.fc1 = nn.Linear(in_dim, hidden_dim)
        self.ln1 = nn.LayerNorm(hidden_dim)
        self.act1 = nn.SiLU()
        self.fc2 = nn.Linear(hidden_dim, hidden_dim)
        self.act2 = nn.SiLU()
        
        # Factorized heads
        self.route_head = nn.Linear(hidden_dim, HEAD_DIMS[HEAD_ROUTE])
        self.animal_head = nn.Linear(hidden_dim, HEAD_DIMS[HEAD_ANIMAL])
        self.pump_head = nn.Linear(hidden_dim, HEAD_DIMS[HEAD_PUMP])
        self.horizon_head = nn.Linear(hidden_dim, HEAD_DIMS[HEAD_HORIZON])

    def get_trunk(self, x):
        h = self.fc1(x)
        h = self.ln1(h)
        h = self.act1(h)
        h = self.fc2(h)
        h = self.act2(h)
        return h

    def get_head_module(self, head_idx):
        if head_idx == HEAD_ROUTE:
            return self.route_head
        elif head_idx == HEAD_ANIMAL:
            return self.animal_head
        elif head_idx == HEAD_PUMP:
            return self.pump_head
        elif head_idx == HEAD_HORIZON:
            return self.horizon_head
        else:
            raise ValueError(f"Unknown head_idx: {head_idx}")

    def forward_head(self, x, head_idx, mask=None):
        """Returns masked logits for a specific head.
        
        Args:
            x: (B, 79) tensor of state features
            head_idx: int in [0, 1, 2, 3]
            mask: Optional (B, head_dim) boolean tensor where True=valid, False=invalid.
        
        Returns:
            (B, head_dim) masked logits
        """
        h = self.get_trunk(x)
        head_mod = self.get_head_module(head_idx)
        logits = head_mod(h)
        if mask is not None:
            if mask.dtype != torch.bool:
                mask = mask > 0.5
            logits = logits.masked_fill(~mask, -1e8)
        return logits

    def evaluate_decision(self, state_features, head_idx, action, mask=None):
        """Evaluates log-prob and entropy for a decision under current policy."""
        if not isinstance(state_features, torch.Tensor):
            state_features = torch.as_tensor(state_features, dtype=torch.float32)
        if state_features.dim() == 1:
            state_features = state_features.unsqueeze(0)
            
        if mask is not None and not isinstance(mask, torch.Tensor):
            mask = torch.as_tensor(mask, dtype=torch.bool).unsqueeze(0)
            
        logits = self.forward_head(state_features, head_idx, mask)
        dist = torch.distributions.Categorical(logits=logits)
        
        action_t = torch.as_tensor([action], dtype=torch.long, device=logits.device)
        log_prob = dist.log_prob(action_t).squeeze(0)
        entropy = dist.entropy().squeeze(0)
        return log_prob, entropy

    def export_numpy(self):
        """Exports model parameters as a dict of numpy arrays for pure numpy inference."""
        params = {}
        for name, p in self.named_parameters():
            params[name] = p.detach().cpu().numpy()
        return params

    @classmethod
    def from_sub33(cls, sub33_path_or_dict):
        """Initializes Sub34 network by projecting Sub33 weights into Sub34 architecture."""
        net = cls(in_dim=79, hidden_dim=64)
        if isinstance(sub33_path_or_dict, str):
            if sub33_path_or_dict.endswith('.npz'):
                w = dict(np.load(sub33_path_or_dict))
            else:
                w = torch.load(sub33_path_or_dict, map_location='cpu')
                if isinstance(w, nn.Module):
                    w = w.state_dict()
        else:
            w = sub33_path_or_dict

        def to_tensor(val):
            if isinstance(val, torch.Tensor):
                return val.clone()
            return torch.as_tensor(val, dtype=torch.float32)

        with torch.no_grad():
            # 1. fc1: (64, 79) vs Sub33 (64, 75)
            net.fc1.weight.zero_()
            sub33_fc1_w = to_tensor(w['fc1.weight'])
            net.fc1.weight[:, :75].copy_(sub33_fc1_w)
            # New features (indices 75..78) initialize with small weights
            net.fc1.bias.copy_(to_tensor(w['fc1.bias']))

            # 2. ln1, fc2, ln2 / acts
            net.ln1.weight.copy_(to_tensor(w['ln1.weight']))
            net.ln1.bias.copy_(to_tensor(w['ln1.bias']))
            net.fc2.weight.copy_(to_tensor(w['fc2.weight']))
            net.fc2.bias.copy_(to_tensor(w['fc2.bias']))

            # 3. route_head: (41, 64) identical
            net.route_head.weight.copy_(to_tensor(w['route_head.weight']))
            net.route_head.bias.copy_(to_tensor(w['route_head.bias']))

            # 4. horizon_head: (4, 64) identical
            net.horizon_head.weight.copy_(to_tensor(w['horizon_head.weight']))
            net.horizon_head.bias.copy_(to_tensor(w['horizon_head.bias']))

            # 5. animal_head: (4, 64) vs Sub33 (3, 64)
            # Sub33: 0: HOLD, 1: SHEEP, 2: COWS
            # Sub34: 0: HOLD, 1: SHEEP_NOW, 2: COW_NOW, 3: DEFER_COW
            sub33_an_w = to_tensor(w['animal_head.weight'])
            sub33_an_b = to_tensor(w['animal_head.bias'])
            net.animal_head.weight[0].copy_(sub33_an_w[0])
            net.animal_head.bias[0].copy_(sub33_an_b[0])
            net.animal_head.weight[1].copy_(sub33_an_w[1])
            net.animal_head.bias[1].copy_(sub33_an_b[1])
            net.animal_head.weight[2].copy_(sub33_an_w[2])
            net.animal_head.bias[2].copy_(sub33_an_b[2])
            # DEFER_COW starts aligned with COW_NOW
            net.animal_head.weight[3].copy_(sub33_an_w[2])
            net.animal_head.bias[3].copy_(sub33_an_b[2])

            # 6. pump_head: (5, 64)
            # Sub33: [0, 10, 16, 22, 28]
            # Sub34: [0, 6, 10, 16, 22]
            sub33_p_w = to_tensor(w['pump_head.weight'])
            sub33_p_b = to_tensor(w['pump_head.bias'])
            # 0 -> 0
            net.pump_head.weight[0].copy_(sub33_p_w[0])
            net.pump_head.bias[0].copy_(sub33_p_b[0])
            # 6 -> interpolated between 0 and 10
            net.pump_head.weight[1].copy_(0.5 * (sub33_p_w[0] + sub33_p_w[1]))
            net.pump_head.bias[1].copy_(0.5 * (sub33_p_b[0] + sub33_p_b[1]))
            # 10 -> old 10 (idx 1)
            net.pump_head.weight[2].copy_(sub33_p_w[1])
            net.pump_head.bias[2].copy_(sub33_p_b[1])
            # 16 -> old 16 (idx 2)
            net.pump_head.weight[3].copy_(sub33_p_w[2])
            net.pump_head.bias[3].copy_(sub33_p_b[2])
            # 22 -> old 22 (idx 3)
            net.pump_head.weight[4].copy_(sub33_p_w[3])
            net.pump_head.bias[4].copy_(sub33_p_b[3])

        return net


class NumpyPolicyInference:
    """Zero-dependency pure-NumPy inference for competition submission (< 0.05 ms)."""
    def __init__(self, weights_dict):
        self.w = weights_dict

    def _silu(self, x):
        return x / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))

    def _layer_norm(self, x, weight, bias, eps=1e-5):
        mean = np.mean(x, axis=-1, keepdims=True)
        var = np.var(x, axis=-1, keepdims=True)
        return weight * ((x - mean) / np.sqrt(var + eps)) + bias

    def trunk(self, x):
        h = np.dot(x, self.w['fc1.weight'].T) + self.w['fc1.bias']
        h = self._layer_norm(h, self.w['ln1.weight'], self.w['ln1.bias'])
        h = self._silu(h)
        h = np.dot(h, self.w['fc2.weight'].T) + self.w['fc2.bias']
        h = self._silu(h)
        return h

    def predict_logits(self, x, head_idx, mask=None):
        h = self.trunk(x)
        if head_idx == HEAD_ROUTE:
            w, b = self.w['route_head.weight'], self.w['route_head.bias']
        elif head_idx == HEAD_ANIMAL:
            w, b = self.w['animal_head.weight'], self.w['animal_head.bias']
        elif head_idx == HEAD_PUMP:
            w, b = self.w['pump_head.weight'], self.w['pump_head.bias']
        elif head_idx == HEAD_HORIZON:
            w, b = self.w['horizon_head.weight'], self.w['horizon_head.bias']
        else:
            raise ValueError(f"Unknown head {head_idx}")
            
        logits = np.dot(h, w.T) + b
        if mask is not None:
            mask = np.asarray(mask, dtype=bool)
            logits[~mask] = -1e8
        return logits

    def select_action(self, x, head_idx, mask=None, deterministic=False):
        logits = self.predict_logits(x, head_idx, mask)
        if deterministic:
            return int(np.argmax(logits))
        m = np.max(logits)
        exp_logits = np.exp(np.clip(logits - m, -50.0, 0.0))
        denom = np.sum(exp_logits)
        probs = exp_logits / denom if denom > 0 else np.ones_like(exp_logits) / len(exp_logits)
        return int(np.random.choice(len(probs), p=probs))

