"""Fine-tune worker_hybrid on the refined M & M & P & Q dataset (data5_mmpq, see make_data.py).

Arms (all start from worker_tokens/1bd911a1879498de/worker_hybrid.pt, lr = parent lr / 4, OneCycle):
  mm_s2  MMPQ rows restyled to slot 2 (MMPQ's data4 slot, which the parent already knows); plays style 2
  mm_s0  MMPQ rows restyled to slot 0 (the parent's DSM slot, the one worker_hybrid plays); plays style 0
Calibration (market thresholds) and validation use only MMPQ games: ep % 40 == 0 / ep % 40 == 20.
The parent is scored on the same validation games, in both slots, as the reference.

Usage: python experiments/sub67_mmpqbc/finetune.py [--epochs 4] [--arms mm_s2,mm_s0]
Outputs go to experiments/sub67_mmpqbc/runs/<arm>.{pt,json,log} and packages/<arm>/main.py.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EBC = ROOT / 'experiments' / 'sub67_entitybc'
os.environ.setdefault('S67_SRC', str(EBC / 'src'))
os.environ.setdefault('S67_NSTYLE', '32')
sys.path.insert(0, str(EBC))

import numpy as np  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402
from torch.nn import functional as fn  # noqa: E402

import base_bc as B  # noqa: E402
import entity_bc as E  # noqa: E402

DATA = ROOT / 'submissions' / 'submission_67' / 'data5_mmpq'
PARENT = EBC / 'worker_tokens' / '1bd911a1879498de' / 'worker_hybrid.pt'
OUT = HERE / 'runs'
ARMS = {'mm_s2': 2, 'mm_s0': 0}


def load(style):
    rows = [json.loads(line) for line in (DATA / 'index.jsonl').open(encoding='utf-8')]
    restyle = {(r['ep'], r['seat']): style for r in rows}
    return E.Data(str(DATA), dev='cuda', restyle=restyle, target_style=style)


def parent_net(dev):
    blob = torch.load(PARENT, map_location=dev, weights_only=False)
    net = E.Model(blob['cfg'], blob['ng']).to(dev)
    net.load_state_dict(blob['net'])
    return blob, net


def finetune(d, name, style, epochs, batch):
    OUT.mkdir(parents=True, exist_ok=True)
    res_path = OUT / (name + '.json')
    if res_path.exists():
        print(name, 'already complete', flush=True)
        return json.loads(res_path.read_text())
    log = open(OUT / (name + '.log'), 'a', buffering=1)

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')

    torch.manual_seed(0)
    blob, net = parent_net(d.dev)
    cfg = dict(blob['cfg'], style=style, lr=blob['cfg']['lr'] / 4, init=str(PARENT.name), data=DATA.name)
    count = sum(n for _, n in d.train_games)
    steps = math.ceil(count / batch)
    opt = torch.optim.AdamW(net.parameters(), lr=cfg['lr'], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, cfg['lr'], total_steps=steps * epochs, pct_start=0.05)
    hist = [dict(epoch=-1, **E.evaluate(net, d, cfg, batch))]
    say(f'{name}: parent on MMPQ val (slot {style}): {json.dumps(hist[0])}')
    say(f'{name}: {count:,} training turns, {steps} steps/epoch, lr {cfg["lr"]:.2e}')
    t0 = time.time()
    for epoch in range(epochs):
        net.train()
        order = torch.from_numpy(B.epoch_starts(d.train_games, 1, np.random.default_rng(1000 + epoch))).to(d.dev)
        su = sm = 0.
        for i in range(steps):
            rows, _, ix, ul, ml, _ = E.run_batch(net, d, order[i * batch:(i + 1) * batch], 1, True)
            lu = fn.cross_entropy(ul, d.UL[ix], label_smoothing=0.02)
            lm = fn.cross_entropy(ml.reshape(-1, E.F.NB), d.M[rows].reshape(-1), label_smoothing=0.02)
            opt.zero_grad(set_to_none=True)
            (lu + .5 * lm).backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.)
            opt.step(); sched.step()
            su += lu.item(); sm += lm.item()
        ev = E.evaluate(net, d, cfg, batch)
        torch.cuda.empty_cache()
        hist.append(dict(epoch=epoch, train_lu=su / steps, train_lm=sm / steps, seconds=time.time() - t0, **ev))
        say(f'{name}: {json.dumps(hist[-1])}')
    cal_ev, p, t = E.evaluate(net, d, cfg, batch, calibration=True)
    tau = B.calibrate(p, t)
    E.atomic_torch(OUT / (name + '.pt'), dict(cfg=cfg, ng=d.NG, tau=tau, net=net.state_dict()))
    res = dict(name=name, cfg=cfg, final=hist[-1], parent=hist[0], calibration=cal_ev, tau=tau, hist=hist,
               status='experimental_not_promoted')
    E.atomic_json(res_path, res)
    log.close()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--epochs', type=int, default=4)
    ap.add_argument('--batch', type=int, default=256)
    ap.add_argument('--arms', default=','.join(ARMS))
    a = ap.parse_args()
    for name in a.arms.split(','):
        d = load(ARMS[name])
        res = finetune(d, name, ARMS[name], a.epochs, a.batch)
        pkg = HERE / 'packages' / name / 'main.py'
        E.export(OUT / (name + '.pt'), pkg)
        print(name, 'parity', json.dumps(E.parity(OUT / (name + '.pt'), d)), flush=True)
        print(name, 'final lu %.4f (parent %.4f)' % (res['final']['lu'], res['parent']['lu']), flush=True)
        del d
        torch.cuda.empty_cache()


if __name__ == '__main__':
    main()
