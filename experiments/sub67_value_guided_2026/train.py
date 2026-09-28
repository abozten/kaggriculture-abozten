"""Cross-fitted value-guided market BC, isolated from the live Sub 67 PPO.

This is a small AWR-style ablation inspired by VGM2P's use of global values.
It is not an implementation of VGM2P's MeanFlow policy.
"""
import argparse
import json
import os
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as Fnn


ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / "submissions" / "submission_67"
sys.path.insert(0, str(S67 / "tools"))
sys.path.insert(0, str(S67 / "src"))
os.environ["S67_NSTYLE"] = "16"
import train as bc  # noqa: E402
import feat  # noqa: E402


def load_data(limit=0):
    base = S67 / "data2"
    meta = {}
    for line in (base / "index.jsonl").open(encoding="utf-8"):
        item = json.loads(line)
        # Seed zero occurs in 28 historical seat-games. Exclude it so all
        # training, calibration and holdout worlds have unique random seeds.
        if item.get("ok") and item.get("seed") != 0:
            meta[(item["ep"], item["seat"])] = item
    paths = sorted(p for p in base.glob("*_*.npz") if tuple(map(int, p.stem.split("_"))) in meta)
    if limit:
        paths = paths[:limit]
    if not paths:
        raise RuntimeError("No valid data2 games in bundle")
    grids, globs, labels, games = [], [], [], []
    for path in paths:
        ep, seat = map(int, path.stem.split("_"))
        with np.load(path) as data:
            grids.append(data["grid"])
            globs.append(data["glob"])
            labels.append(data["mlab"])
        games.append(meta[(ep, seat)])
    lengths = np.array([len(a) for a in labels], dtype=np.int32)
    game_of_row = np.repeat(np.arange(len(games), dtype=np.int32), lengths)
    return (np.concatenate(grids), np.concatenate(globs), np.concatenate(labels),
            game_of_row, games)


class Critic(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(dim, 128), nn.ReLU(), nn.Linear(128, 128),
                                 nn.ReLU(), nn.Linear(128, 1))

    def forward(self, x):
        return self.net(x).squeeze(-1)


def normalized_scores(games, train_games):
    score = np.empty(len(games), np.float32)
    margin = np.array([g["money"][g["seat"]] - g["money"][1 - g["seat"]]
                       for g in games], np.float32)
    groups = [(g["style"], g["seat"]) for g in games]
    stats = {}
    for group in sorted(set(groups)):
        idx = [i for i in train_games if groups[i] == group]
        if len(idx) < 8:
            raise RuntimeError(f"Too few training games for {group}: {len(idx)}")
        med = float(np.median(margin[idx]))
        scale = max(5000.0, float(np.median(np.abs(margin[idx] - med))) * 1.4826)
        stats[str(group)] = dict(n=len(idx), median=med, scale=scale)
        for i, g in enumerate(groups):
            if g == group:
                score[i] = np.clip((margin[i] - med) / scale, -3, 3)
    return score, stats


def market_features(net, grids, globs, batch):
    feats = []
    net.eval()
    with torch.inference_mode():
        for start in range(0, len(grids), batch):
            h, pooled, gp = net.trunk(grids[start:start + batch], globs[start:start + batch])
            feats.append(torch.cat([pooled, h.amax((2, 3)), gp], 1).half())
    return torch.cat(feats)


def crossfit_values(features, game_of_row, games, train_games, scores, epochs, seed):
    device = features.device
    predictions = torch.full((len(features),), float("nan"), device=device)
    fold = np.array([((g["seed"] * 1315423911 + g["seat"] * 2654435761) & 0xffffffff) % 4
                     for g in games], np.int8)
    game_of_row_cpu = game_of_row.cpu().numpy()
    for held in range(4):
        fit_games = set(int(i) for i in train_games if fold[i] != held)
        pred_games = set(int(i) for i in train_games if fold[i] == held)
        fit_daily = np.array([i for i in range(0, len(features), 24)
                              if game_of_row_cpu[i] in fit_games], np.int32)
        pred_rows = np.array([i for i, gi in enumerate(game_of_row_cpu) if gi in pred_games], np.int32)
        critic = Critic(features.shape[1]).to(device)
        optimizer = torch.optim.AdamW(critic.parameters(), lr=5e-4, weight_decay=1e-3)
        fit_daily = torch.from_numpy(fit_daily).to(device)
        for epoch in range(epochs):
            order = fit_daily[torch.randperm(len(fit_daily), device=device)]
            for rows in order.split(4096):
                target = scores[game_of_row[rows]]
                loss = Fnn.smooth_l1_loss(critic(features[rows].float()), target)
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
        critic.eval()
        with torch.inference_mode():
            for block in np.array_split(pred_rows, max(1, (len(pred_rows) + 8191) // 8192)):
                if len(block):
                    rows = torch.from_numpy(block).to(device)
                    predictions[rows] = critic(features[rows].float())
        print(f"critic fold {held + 1}/4: fit {len(fit_daily)} daily states, predict {len(pred_rows)} turns", flush=True)
    return predictions


def save_candidate(net, name, cal_rows, grids, globs, labels, batch):
    from subprocess import run
    model_dir = S67 / "models"
    model_dir.mkdir(exist_ok=True)
    torch.save(net.state_dict(), model_dir / f"{name}.pt")
    bc.export(net, str(model_dir / f"{name}.npz"))
    probabilities = []
    net.eval()
    with torch.inference_mode():
        for rows in cal_rows.split(batch):
            h, pooled, gp = net.trunk(grids[rows], globs[rows])
            probabilities.append((1 - torch.softmax(net.market_logits(h, pooled, gp), 2)[:, :, 0]).cpu())
    p = torch.cat(probabilities).numpy()
    target = (labels[cal_rows] > 0).cpu().numpy()
    tau = [float(np.quantile(p[:, k], 1 - target[:, k].mean()))
           if target[:, k].any() else 0.5 for k in range(feat.NM)]
    (model_dir / f"{name}.json").write_text(json.dumps({"tau": tau}), encoding="utf-8")
    run([sys.executable, str(S67 / "tools" / "build.py"), name, name, "14", "1", "1"],
        check=True, cwd=str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--critic-epochs", type=int, default=12)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--strength", type=float, default=0.5)
    ap.add_argument("--beta", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=260928)
    ap.add_argument("--limit-games", type=int, default=0, help="syntax smoke only; no candidate build")
    args = ap.parse_args()
    if args.epochs < 1 or args.critic_epochs < 1 or args.batch < 1 or args.beta <= 0:
        ap.error("epochs, critic-epochs, batch and beta must be positive")
    if not 0 <= args.strength <= 1:
        ap.error("strength must be in [0,1]")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    t0 = time.time()
    grid_np, glob_np, lab_np, game_np, games = load_data(args.limit_games)
    if args.limit_games:
        print(f"loaded {len(games)} games, {len(grid_np)} turns; syntax smoke complete")
        return
    if not torch.cuda.is_available():
        raise RuntimeError("This experiment requires a CUDA GPU; run it on Colab A100")
    game_split = np.array([g["ep"] % 20 for g in games], np.int8)
    tr_games = np.flatnonzero((game_split != 0) & (game_split != 1))
    cal_games = np.flatnonzero(game_split == 1)
    val_games = np.flatnonzero(game_split == 0)
    if min(len(tr_games), len(cal_games), len(val_games)) == 0:
        raise RuntimeError("Missing train, calibration or validation game split")
    score_np, stats = normalized_scores(games, tr_games)
    device = "cuda"
    grids = torch.from_numpy(grid_np).to(device)
    globs = torch.from_numpy(glob_np).to(device)
    labels = torch.from_numpy(lab_np).long().to(device)
    game_of_row = torch.from_numpy(game_np).long().to(device)
    scores = torch.from_numpy(score_np).to(device)
    ng = globs.shape[1]
    assert ng == 168, f"data2 expected 168 global features, got {ng}"
    net = bc.Net(128, 6, ng).to(device)
    net.load_state_dict(torch.load(S67 / "models" / "v2.pt", map_location=device, weights_only=True))
    print(f"loaded {len(games)} games, {len(grids)} turns; split {len(tr_games)}/{len(cal_games)}/{len(val_games)} games", flush=True)
    features = market_features(net, grids, globs, args.batch)
    prediction = crossfit_values(features, game_of_row, games, tr_games, scores, args.critic_epochs, args.seed)
    del features
    train_mask = torch.from_numpy(np.isin(game_np, tr_games)).to(device)
    train_rows = train_mask.nonzero().squeeze(1)
    cal_rows = torch.from_numpy(np.flatnonzero(np.isin(game_np, cal_games))).to(device)
    val_rows = torch.from_numpy(np.flatnonzero(np.isin(game_np, val_games))).to(device)
    adv = scores[game_of_row[train_rows]] - prediction[train_rows]
    raw_weight = torch.exp((adv / args.beta).clamp(-1.5, 1.5)).clamp(0.5, 2.0)
    weights = torch.ones(len(grids), device=device)
    weights[train_rows] = 1 + args.strength * (raw_weight / raw_weight.mean() - 1)
    print(f"crossfit advantage mean {adv.mean().item():+.3f}, std {adv.std().item():.3f}; "
          f"weight range {weights[train_rows].min().item():.3f}..{weights[train_rows].max().item():.3f}", flush=True)
    for name, param in net.named_parameters():
        param.requires_grad_(name.startswith(("m1.", "m2.", "m3.")))
    optimizer = torch.optim.AdamW((p for p in net.parameters() if p.requires_grad), lr=1e-4, weight_decay=1e-4)
    output = []

    def nll(rows):
        net.eval()
        total = n = 0
        with torch.inference_mode():
            for block in rows.split(args.batch):
                h, pooled, gp = net.trunk(grids[block], globs[block])
                logits = net.market_logits(h, pooled, gp)
                total += Fnn.cross_entropy(logits.reshape(-1, feat.NB), labels[block].reshape(-1),
                                           reduction="sum").item()
                n += labels[block].numel()
        return total / n

    baseline_nll = nll(val_rows)
    print(f"frozen v2 heldout market NLL {baseline_nll:.5f}", flush=True)
    for epoch in range(1, args.epochs + 1):
        net.train()
        order = train_rows[torch.randperm(len(train_rows), device=device)]
        total = 0.0
        for block in order.split(args.batch):
            with torch.no_grad():
                h, pooled, gp = net.trunk(grids[block], globs[block])
            logits = net.market_logits(h, pooled, gp)
            loss = Fnn.cross_entropy(logits.reshape(-1, feat.NB), labels[block].reshape(-1),
                                     reduction="none").view(-1, feat.NM).mean(1)
            loss = (loss * weights[block]).mean()
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_((p for p in net.parameters() if p.requires_grad), 1.0)
            optimizer.step()
            total += float(loss)
        name = f"vg26_s{round(args.strength * 100):02d}_e{epoch}"
        row = dict(name=name, epoch=epoch, train_loss=total / ((len(order) + args.batch - 1) // args.batch),
                   heldout_market_nll=nll(val_rows), baseline_market_nll=baseline_nll)
        output.append(row)
        print(json.dumps(row), flush=True)
        save_candidate(net, name, cal_rows, grids, globs, labels, args.batch)
    report = dict(method="cross-fitted value-weighted market BC; simplified VGM2P-inspired ablation",
                  source="arxiv:2604.08174", seed=args.seed, strength=args.strength, beta=args.beta,
                  split=dict(train=len(tr_games), calibrate=len(cal_games), holdout=len(val_games)),
                  normalization=stats, elapsed_sec=round(time.time() - t0), candidates=output,
                  status="experimental, not promoted; requires paired closed-loop validation")
    dest = ROOT / "experiments" / "sub67_value_guided_2026" / f"result_s{round(args.strength * 100):02d}.json"
    dest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"report {dest}", flush=True)


if __name__ == "__main__":
    main()
