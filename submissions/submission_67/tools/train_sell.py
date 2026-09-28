"""Fit a GPU residual value model to exact C++ one-turn sale counterfactuals.

Usage: python submissions/submission_67/tools/train_sell.py ORACLE.csv OUT.npz
The two held-out loss episodes are excluded from updates. No baseline file is edited.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F

from sell_features import features

HOLDOUT = {114405701, 114540402}


class Net(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.fc1 = nn.Linear(n, 48)
        self.fc2 = nn.Linear(48, 32)
        self.fc3 = nn.Linear(32, 1)

    def forward(self, x):
        return self.fc3(F.relu(self.fc2(F.relu(self.fc1(x))))).squeeze(-1)


def main():
    csv, output = map(Path, sys.argv[1:3])
    df = pd.read_csv(csv)
    df = df[(df.had_sell == 0) & (df.stock > 0)].copy()
    x = np.stack([features(r) for r in df.to_dict('records')])
    y = np.clip(df.delta.to_numpy(np.float32), -3000, 3000) / 1000
    train = ~df.episode.isin(HOLDOUT).to_numpy()
    valid = ~train
    if valid.sum() == 0 or train.sum() == 0:
        raise ValueError('missing train or held-out episodes')
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print('device', device, 'train', train.sum(), 'holdout', valid.sum(), 'features', x.shape[1], flush=True)
    torch.manual_seed(67)
    net = Net(x.shape[1]).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.002, weight_decay=0.001)
    xt = torch.from_numpy(x[train]).to(device)
    yt = torch.from_numpy(y[train]).to(device)
    xv = torch.from_numpy(x[valid]).to(device)
    yv = torch.from_numpy(y[valid]).to(device)
    for epoch in range(81):
        net.train()
        perm = torch.randperm(len(xt), device=device)
        for idx in perm.split(512):
            loss = F.huber_loss(net(xt[idx]), yt[idx], delta=0.5)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        if epoch % 20 == 0 or epoch == 80:
            net.eval()
            with torch.no_grad():
                pred = net(xv).cpu().numpy() * 1000
                mae = float(np.mean(np.abs(pred - df.delta.to_numpy()[valid])))
                choose = pred > 150
                realized = df.delta.to_numpy()[valid][choose]
                print('epoch', epoch, 'valid_huber', round(F.huber_loss(net(xv), yv, delta=0.5).item(), 4),
                      'mae', round(mae, 1), 'chosen', int(choose.sum()),
                      'one_turn_delta_sum', round(float(realized.sum())), flush=True)
    sd = net.cpu().state_dict()
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez(output, **{k: v.numpy() for k, v in sd.items()})
    meta = dict(train_episodes=sorted(map(int, set(df.episode) - HOLDOUT)), holdout_episodes=sorted(HOLDOUT),
                rows=int(len(df)), cuda=device == 'cuda', threshold=150, source=str(csv))
    output.with_suffix('.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('saved', output, flush=True)


if __name__ == '__main__':
    main()
