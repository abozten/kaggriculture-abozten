"""GPU contextual-bandit pilot from C++ purchase-order counterfactual rewards.

This trains only on loss tapes, with two whole episodes held out. Its reward is
the final margin after one edit and the recorded future action tape. The fixed
future means this is a screen; promotion requires closed-loop games.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F

HOLDOUT = {114405701, 114540402}


def features(df):
    n = len(df)
    x = np.zeros((n, 3 + 6 + 12 + 11), np.float32)
    x[np.arange(n), df.variant.to_numpy()] = 1
    x[np.arange(n), 3 + df.op.to_numpy() - 1] = 1
    x[np.arange(n), 9 + df.item.to_numpy()] = 1
    start = 21
    for col, div in [('step', 720), ('count', 30), ('own_money', 100000),
                     ('opp_money', 100000), ('own_units', 16), ('own_sheep', 30),
                     ('own_cow', 20), ('price', 200), ('order', 10),
                     ('seat', 1), ('step', 24)]:
        x[:, start] = df[col].to_numpy(np.float32) / div
        start += 1
    return x


class Net(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.layers = nn.Sequential(nn.Linear(d, 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 1))

    def forward(self, x):
        return self.layers(x).squeeze(-1)


def main():
    data, out = map(Path, sys.argv[1:3])
    df = pd.read_csv(data)
    x = features(df)
    positive = (df.delta.to_numpy() > 1000).astype(np.float32)
    train = ~df.episode.isin(HOLDOUT).to_numpy()
    valid = ~train
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print('device', device, 'train', int(train.sum()), 'holdout', int(valid.sum()),
          'positive rate', round(float(positive[train].mean()), 3), flush=True)
    torch.manual_seed(6702)
    net = Net(x.shape[1]).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.001, weight_decay=0.01)
    xt = torch.from_numpy(x[train]).to(device)
    yt = torch.from_numpy(positive[train]).to(device)
    xv = torch.from_numpy(x[valid]).to(device)
    yv = torch.from_numpy(positive[valid]).to(device)
    selected = df[valid].reset_index(drop=True)
    for ep in range(41):
        net.train()
        for ids in torch.randperm(len(xt), device=device).split(512):
            loss = F.binary_cross_entropy_with_logits(net(xt[ids]), yt[ids])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        if ep in (0, 10, 20, 30, 40):
            net.eval()
            with torch.no_grad():
                p = torch.sigmoid(net(xv)).cpu().numpy()
                val_loss = F.binary_cross_entropy_with_logits(net(xv), yv).item()
            print('epoch', ep, 'val_bce', round(val_loss, 4), flush=True)
            for threshold in (0.5, 0.7, 0.9):
                chosen = selected[p > threshold]
                print(' threshold', threshold, 'n', len(chosen), 'precision',
                      round(float((chosen.delta > 1000).mean()), 3) if len(chosen) else None,
                      'one_turn_delta_sum', round(float(chosen.delta.sum())), flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, **{k: v.detach().cpu().numpy() for k, v in net.state_dict().items()})
    out.with_suffix('.json').write_text(json.dumps(dict(cuda=device == 'cuda', train_episodes=sorted(map(int, set(df.episode)-HOLDOUT)),
                                                        holdout_episodes=sorted(HOLDOUT), rows=len(df)), indent=2), encoding='utf-8')
    print('saved', out, flush=True)


if __name__ == '__main__':
    main()
