"""Paired first-episode screen of a GPU macro policy against option-0 Sub25.

Both pools start with the same RNG seed, opponent mix, and game count. Only the
first episode from each row is scored, before auto-reset can change the pairing.
This C++ bridge screen is research evidence, not official Kaggle validation.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "rl" / "engine"
sys.path.insert(0, str(ENGINE))
from kagpool import KagPool  # noqa: E402
from train_ppo import Net  # noqa: E402


def first_episodes(pool, policy=None, sample=False, device="cuda"):
    obs, mask, dtype, valid = pool.reset()
    initial = (obs[::2].copy(), mask[::2].copy(), dtype[::2].copy(), valid[::2].copy())
    margins = np.full(pool.n_games, np.nan, dtype=np.float64)
    deviations = 0
    decisions = 0
    for _ in range(1000):
        actions = np.zeros(pool.rows, dtype=np.int32)
        active = np.flatnonzero(valid[::2] & np.isnan(margins))
        if policy is not None and len(active):
            rows = 2 * active
            with torch.inference_mode():
                x = torch.as_tensor(obs[rows].copy(), device=device)
                m = torch.as_tensor(mask[rows].copy(), device=device)
                d = torch.as_tensor(dtype[rows].copy(), device=device, dtype=torch.long)
                logits, _ = policy(x, m, d)
                chosen = (torch.distributions.Categorical(logits=logits).sample() if sample
                          else logits.argmax(dim=1)).cpu().numpy()
            actions[rows] = chosen
            deviations += int(np.count_nonzero(chosen))
            decisions += len(chosen)
        obs, mask, dtype, valid, _, done, _, margin = pool.step(actions)
        new = np.flatnonzero(done[::2] & np.isnan(margins))
        margins[new] = margin[2 * new]
        if np.isfinite(margins).all():
            return initial, margins, deviations, decisions
    raise RuntimeError("first episodes did not finish within 1000 decision steps")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--games", type=int, default=256)
    ap.add_argument("--seed", type=int, default=76260926)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    kw = dict(n_games=args.games, threads=args.threads, seed=args.seed,
              p_default=1.0, p_random=0.0, p_tape=0.0, p_self=0.0)
    baseline = KagPool(**kw)
    candidate = KagPool(**kw)
    try:
        net = Net(candidate.obs_dim, candidate.n_actions, 10).to(device)
        ckpt = torch.load(args.checkpoint, map_location=device, weights_only=False)
        net.load_state_dict(ckpt["net"])
        net.eval()
        initial_base, base, _, _ = first_episodes(baseline)
        initial_cand, cand, deviations, decisions = first_episodes(candidate, net, args.sample, device)
        if not all(np.array_equal(a, b) for a, b in zip(initial_base, initial_cand)):
            raise RuntimeError("paired pools did not start in identical observations")
        delta = cand - base
        result = {
            "status": "C++ bridge screen only",
            "checkpoint": str(Path(args.checkpoint).resolve()),
            "checkpoint_sha256": sha256(args.checkpoint),
            "data_sha256": sha256(ENGINE / "data" / "sub25.txt"),
            "dll_sha256": sha256(ENGINE / "pool" / "kagpool.dll"),
            "policy": "sample" if args.sample else "greedy",
            "device": device,
            "seed": args.seed,
            "opponent": "frozen option-0 Sub25",
            "pairs": args.games,
            "mean_delta": float(delta.mean()),
            "median_delta": float(np.median(delta)),
            "positive": int((delta > 0).sum()),
            "negative": int((delta < 0).sum()),
            "tied": int((delta == 0).sum()),
            "baseline_mean_margin": float(base.mean()),
            "candidate_mean_margin": float(cand.mean()),
            "nondefault_decisions": deviations,
            "total_decisions": decisions,
            "rows": [{"game": i, "baseline_margin": int(base[i]),
                      "candidate_margin": int(cand[i]), "delta": int(delta[i])}
                     for i in range(args.games)],
        }
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
    finally:
        baseline.close()
        candidate.close()


if __name__ == "__main__":
    main()
