"""Train the DSM behavioural clone on data/*.npz (dump.py). All data lives on the GPU.

    python submissions/submission_67/tools/train.py NAME [epochs=12] [width=128] [blocks=4]

Writes models/NAME.pt (torch) and models/NAME.npz (numpy weights for src/net.py); log models/NAME.log.
Hold-out: games whose ep % 20 == 0.
Env: S67_STYLES=0,3 keeps only those style slots; S67_INIT=v4 starts from models/v4.pt (fine-tune); S67_LR=5e-4 max lr (default 2e-3).
"""
import glob, json, math, os, sys, time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fn

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(S67, 'src'))
import feat as F  # noqa: E402

DEV = 'cuda'
# numeric grid channels (all but cls/ocls) and their scale
NUM = [(F.CH.index(c), s) for c, s in [('age', 31), ('yield', 15), ('done', 1), ('miss', 3), ('boost', 1), ('left', 3),
                                       ('care', 15), ('ripe', 1), ('wait', 15), ('units', 15), ('shed', 1), ('window', 1)]]


class Net(nn.Module):
    def __init__(self, width=128, blocks=4, ng=F.NG):
        super().__init__()
        self.ecls = nn.Embedding(F.NCLS, 16)
        self.eocls = nn.Embedding(F.NCLS, 8)
        cin = 16 + 8 + len(NUM) + 2
        self.gproj = nn.Linear(ng, 64)       # global width follows the dataset (data 144, data2 168, data4 184)
        self.stem = nn.Conv2d(cin, width, 3, padding=1)
        self.gstem = nn.Linear(64, width)
        self.blocks = nn.ModuleList([nn.ModuleList([nn.Conv2d(width, width, 3, padding=1),
                                                    nn.Conv2d(width, width, 3, padding=1)]) for _ in range(blocks)])
        self.eidx = nn.Embedding(F.MAX_UNITS, 16)
        uin = 2 * width + 64 + 16 + 2 * len(F.ITEMS)
        self.u1, self.u2, self.u3 = nn.Linear(uin, 256), nn.Linear(256, 256), nn.Linear(256, F.NV)
        min_ = 2 * width + 64
        self.m1, self.m2, self.m3 = nn.Linear(min_, 256), nn.Linear(256, 256), nn.Linear(256, F.NM * F.NB)
        yy, xx = torch.meshgrid(torch.arange(10), torch.arange(10), indexing='ij')
        self.register_buffer('coords', torch.stack([xx, yy]).float() / 9)
        self.register_buffer('scale', torch.tensor([s for _, s in NUM], dtype=torch.float32).view(1, -1, 1, 1))
        self.num_idx = [i for i, _ in NUM]

    def trunk(self, grid, glob):
        B = grid.shape[0]
        g = grid.long()
        x = torch.cat([self.ecls(g[:, 0]).permute(0, 3, 1, 2), self.eocls(g[:, F.CH.index('ocls')]).permute(0, 3, 1, 2),
                       grid[:, self.num_idx].float() / self.scale, self.coords.expand(B, 2, 10, 10)], 1)
        gp = Fn.relu(self.gproj(glob.float()))
        h = Fn.relu(self.stem(x) + self.gstem(gp)[:, :, None, None])
        for c1, c2 in self.blocks:
            h = Fn.relu(h + c2(Fn.relu(c1(h))))
        pooled = h.mean((2, 3))
        return h, pooled, gp

    def units_logits(self, h, pooled, gp, ut, units):
        # ut: turn row within batch; units: [K, NU]
        x, y = units[:, 1].long(), units[:, 2].long()
        at = h[ut, :, y, x]
        inv = units[:, 3:].float()
        z = torch.cat([at, pooled[ut], gp[ut], self.eidx(units[:, 0].long()), inv / 10, torch.log1p(inv)], 1)
        return self.u3(Fn.relu(self.u2(Fn.relu(self.u1(z)))))

    def market_logits(self, h, pooled, gp):
        z = torch.cat([pooled, h.amax((2, 3)), gp], 1)
        return self.m3(Fn.relu(self.m2(Fn.relu(self.m1(z))))).view(-1, F.NM, F.NB)


def load():
    """all ok seat-games of S67_DATA into preallocated arrays (index.jsonl carries turns/units per game)"""
    D = os.path.join(S67, os.environ.get('S67_DATA', 'data'))
    idx = {}
    styles = os.environ.get('S67_STYLES')
    styles = set(map(int, styles.split(','))) if styles else None
    for l in open(os.path.join(D, 'index.jsonl')):
        m = json.loads(l)
        if m['ok'] and (styles is None or m['style'] in styles):
            idx[(m['ep'], m['seat'])] = m
    files = []
    for p in sorted(glob.glob(os.path.join(D, '*.npz'))):
        ep, seat = map(int, os.path.basename(p)[:-4].split('_'))
        if (ep, seat) in idx:
            files.append((p, ep, idx[(ep, seat)]))
    T = sum(m['turns'] for _, _, m in files)
    K = sum(m['units'] for _, _, m in files)
    NGd = np.load(files[0][0])['glob'].shape[1]
    G = np.empty((T, F.NCH, 10, 10), np.int8); Gl = np.empty((T, NGd), np.float16); M = np.empty((T, F.NM), np.int8)
    UT = np.empty(K, np.int32); U = np.empty((K, F.NU), np.int16); UL = np.empty(K, np.int8); split = np.empty(T, bool)
    r = k = 0
    for p, ep, m in files:
        d = np.load(p)
        n, u = len(d['mlab']), len(d['ulab'])
        G[r:r + n] = d['grid']; Gl[r:r + n] = d['glob']; M[r:r + n] = d['mlab']; split[r:r + n] = ep % 20 == 0
        UT[k:k + u] = d['ut'] + r; U[k:k + u] = d['units']; UL[k:k + u] = d['ulab']
        r += n; k += u
    assert r == T and k == K
    return G, Gl, M, UT, U, UL, split, len(files)


def export(net, path):
    sd = {k: v.detach().cpu().numpy().astype(np.float32) for k, v in net.state_dict().items()}
    np.savez_compressed(path, **sd)


def main():
    name = sys.argv[1]
    epochs = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 128
    blocks = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    os.makedirs(os.path.join(S67, 'models'), exist_ok=True)
    log = open(os.path.join(S67, 'models', name + '.log'), 'a', buffering=1)

    def say(*a):
        s = ' '.join(map(str, a)); print(s, flush=True); log.write(s + '\n')

    t0 = time.time()
    G, Gl, M, UT, U, UL, split, ngames = load()
    say('loaded', ngames, 'seat-games', len(G), 'turns', len(U), 'units', '%.0fs' % (time.time() - t0))
    G, Gl, M = torch.from_numpy(G).to(DEV), torch.from_numpy(Gl).to(DEV), torch.from_numpy(M).long().to(DEV)
    U, UL = torch.from_numpy(U).to(DEV), torch.from_numpy(UL).long().to(DEV)
    UT = torch.from_numpy(UT).long().to(DEV)
    # per-turn unit ranges (units are stored grouped by turn in increasing order)
    counts = torch.bincount(UT, minlength=len(G))
    start = torch.cumsum(counts, 0) - counts
    split = torch.from_numpy(split).to(DEV)
    tr_rows = torch.nonzero(~split).squeeze(1)
    va_rows = torch.nonzero(split).squeeze(1)
    say('train turns', len(tr_rows), 'val turns', len(va_rows))

    net = Net(width, blocks, Gl.shape[1]).to(DEV)
    if os.environ.get('S67_INIT'):
        prior = torch.load(os.path.join(S67, 'models', os.environ['S67_INIT'] + '.pt'), map_location=DEV, weights_only=True)
        if prior['gproj.weight'].shape[1] < net.gproj.weight.shape[1]:
            old_width = prior['gproj.weight'].shape[1]
            assert prior['gproj.weight'].shape[0] == net.gproj.weight.shape[0]
            expanded = torch.zeros_like(net.gproj.weight)
            expanded[:, :old_width] = prior['gproj.weight']
            prior['gproj.weight'] = expanded
            say('expanded gproj', old_width, 'to', expanded.shape[1], 'with zero new columns')
        net.load_state_dict(prior)
        say('init from', os.environ['S67_INIT'])
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    B = 512
    steps_ep = len(tr_rows) // B
    total = steps_ep * epochs
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=float(os.environ.get('S67_LR', 2e-3)), total_steps=total, pct_start=0.05)

    def batch(rows):
        c = counts[rows]
        ut = torch.repeat_interleave(torch.arange(len(rows), device=DEV), c)
        off = torch.arange(int(c.sum()), device=DEV) - torch.repeat_interleave(torch.cumsum(c, 0) - c, c)
        uidx = torch.repeat_interleave(start[rows], c) + off
        return ut, uidx

    def losses(rows, train=True):
        ut, uidx = batch(rows)
        h, pooled, gp = net.trunk(G[rows], Gl[rows])
        ul = net.units_logits(h, pooled, gp, ut, U[uidx])
        ml = net.market_logits(h, pooled, gp)
        lu = Fn.cross_entropy(ul, UL[uidx], label_smoothing=0.02 if train else 0.0)
        lm = Fn.cross_entropy(ml.reshape(-1, F.NB), M[rows].reshape(-1), label_smoothing=0.02 if train else 0.0)
        return lu, lm, ul, ml, uidx

    def evaluate():
        net.eval()
        n = cu = 0; nm = cm = 0; nz = cz = 0; lus = lms = 0.0; k = 0; turn_ok = tn = 0
        with torch.no_grad():
            for i in range(0, len(va_rows), 2048):
                rows = va_rows[i:i + 2048]
                lu, lm, ul, ml, uidx = losses(rows, False)
                lus += lu.item(); lms += lm.item(); k += 1
                pu = ul.argmax(1); cu += (pu == UL[uidx]).sum().item(); n += len(uidx)
                pm = ml.argmax(2); tgt = M[rows]
                cm += (pm == tgt).sum().item(); nm += tgt.numel()
                mask = tgt > 0; nz += mask.sum().item(); cz += ((pm == tgt) & mask).sum().item()
                turn_ok += (pm == tgt).all(1).sum().item(); tn += len(rows)
        net.train()
        return dict(lu=lus / k, lm=lms / k, uacc=cu / n, macc=cm / nm, mnz=cz / max(nz, 1), mturn=turn_ok / tn)

    step = 0
    for ep in range(epochs):
        perm = tr_rows[torch.randperm(len(tr_rows), device=DEV)]
        su = sm = 0.0
        for i in range(steps_ep):
            rows = perm[i * B:(i + 1) * B]
            lu, lm, *_ = losses(rows)
            loss = lu + 0.5 * lm
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step(); sched.step(); step += 1
            su += lu.item(); sm += lm.item()
        ev = evaluate()
        say('ep %d  train lu %.4f lm %.4f  val %s  %.0fs' % (ep, su / steps_ep, sm / steps_ep,
                                                         ' '.join('%s %.4f' % kv for kv in ev.items()), time.time() - t0))
        torch.save(net.state_dict(), os.path.join(S67, 'models', name + '.pt'))
        export(net, os.path.join(S67, 'models', name + '.npz'))
    tau = calibrate(net, G, Gl, M, va_rows, counts, start, U)
    json.dump(dict(tau=tau), open(os.path.join(S67, 'models', name + '.json'), 'w'))
    say('tau', ' '.join('%s=%.3f' % (k, t) for k, t in zip(F.MKEYS, tau)))
    say('done')


def calibrate(net, G, Gl, M, va_rows, counts, start, U):
    """per market key: threshold on P(count>0) so the held-out positive rate equals DSM's"""
    net.eval()
    P = []
    with torch.no_grad():
        for i in range(0, len(va_rows), 2048):
            rows = va_rows[i:i + 2048]
            h, pooled, gp = net.trunk(G[rows], Gl[rows])
            P.append(1 - torch.softmax(net.market_logits(h, pooled, gp), 2)[:, :, 0])
    P = torch.cat(P).cpu().numpy()
    T = (M[va_rows] > 0).cpu().numpy()
    tau = []
    for k in range(F.NM):
        r = T[:, k].mean()
        tau.append(float(np.quantile(P[:, k], 1 - r)) if r > 0 else 0.5)
    return tau


if __name__ == '__main__':
    main()
