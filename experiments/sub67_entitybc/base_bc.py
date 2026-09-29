"""Sub 67 sequence-BC experiment: CNN vs transformer / GRU behavioural clones on data4 (v4 data, top-20 teams).

Same demos, features (feat.py), action heads and hold-out (ep % 20 == 0) as tools/train.py. Arms differ only in:
  trunk     'cnn' (v4: width 160, 8 residual blocks) | 'vit' (transformer over 100 tile tokens + 1 global token)
  prev      1 = feed a_{t-1}: previous market buckets, bag of last turn's unit ops, each unit's own previous op
  temporal  'none' (context 1) | 'gru' | 'tf' (causal transformer over the last L turns)
  chunk     K > 1 = ACT-style auxiliary loss on market labels t+1..t+K-1 (decoding still uses t only)

Temporal arms train on full-length chunks of L consecutive turns, scoring every position; evaluation reproduces the
agent's sliding window (each held-out turn sees between L/2 and L turns of context). The feat module comes from
$S67_SRC (default /content/s67/src).
"""
import glob
import json
import math
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fn

sys.path.insert(0, os.environ.get('S67_SRC', '/content/s67/src'))
import feat as F  # noqa: E402

NUMCH = [('age', 31), ('yield', 15), ('done', 1), ('miss', 3), ('boost', 1), ('left', 3), ('care', 15), ('ripe', 1),
         ('wait', 15), ('units', 15), ('shed', 1), ('window', 1)]

_CNN = dict(trunk='cnn', width=160, blocks=8)
_VIT = dict(trunk='vit', d=256, layers=6, heads=8)
_TF = dict(temporal='tf', d_hist=256, hlayers=4, hheads=8)
ARMS = {
    # context-1 controls
    'cnn':        dict(_CNN, prev=0, temporal='none', L=1, lr=2e-3),      # = v4 recipe
    'cnn_prev':   dict(_CNN, prev=1, temporal='none', L=1, lr=2e-3),      # a_{t-1} only, no long history
    'vit':        dict(_VIT, prev=0, temporal='none', L=1, lr=5e-4),      # transformer instead of CNN, per turn
    # history
    'gru64':      dict(_CNN, prev=1, temporal='gru', d_hist=256, L=64, lr=1e-3),
    'tf64':       dict(**_CNN, **_TF, prev=1, L=64, lr=1e-3),
    'tf128':      dict(**_CNN, **_TF, prev=1, L=128, lr=1e-3),
    'tf64_chunk': dict(**_CNN, **_TF, prev=1, L=64, chunk=8, lr=1e-3),
    'vit_tf64':   dict(**_VIT, **_TF, prev=1, L=64, lr=5e-4),
}
# v4df recipe: fine-tune a finished arm on DSM rows only (style 0) for 6 epochs at 1/4 of its learning rate.
# Held-out metrics of these arms are on DSM games only: compare them with each other, not with the table above.
for _a in ('cnn', 'vit', 'vit_tf64'):
    ARMS[_a + '_d'] = dict(ARMS[_a], init=_a, styles=[0], epochs=6, lr=ARMS[_a]['lr'] / 4)
# vit2 = vit on the refreshed data4 (7,597 seat-games, styles 0-26); vit2_m = the same recipe on M & M & P & Q rows
# (style 2, ladder #1) instead of DSM.
ARMS['vit2'] = dict(ARMS['vit'])
ARMS['vit2_m'] = dict(ARMS['vit2'], init='vit2', styles=[2], epochs=6, lr=ARMS['vit2']['lr'] / 4)


# ---------------------------------------------------------------- data
class Data:
    """all ok seat-games of a dump.py directory on the GPU, plus the previous-action features"""

    def __init__(self, root, dev='cuda', styles=None, frac=1.0, threads=16, host_grid=False, restyle=None):
        """host_grid: keep grid + glob (the two big per-turn arrays) in host RAM and gather each batch to dev
        restyle: {(ep, seat): style} moves those seat-games to another style slot (glob one-hot rewritten at load)"""
        restyle = restyle or {}
        t0 = time.time()
        idx = {}
        for line in open(os.path.join(root, 'index.jsonl')):
            m = json.loads(line)
            if m['ok'] and (styles is None or m['style'] in styles):
                idx[(m['ep'], m['seat'])] = m
        files = []
        for p in sorted(glob.glob(os.path.join(root, '*.npz'))):
            ep, seat = map(int, os.path.basename(p)[:-4].split('_'))
            if (ep, seat) in idx:
                files.append((p, ep, idx[(ep, seat)]))
        if frac < 1:
            files = files[:max(40, int(len(files) * frac))]
        T = sum(m['turns'] for _, _, m in files)
        K = sum(m['units'] for _, _, m in files)
        ng = np.load(files[0][0])['glob'].shape[1]
        assert ng == F.NG, 'glob width %d != feat.NG %d (wrong feat.py / S67_NSTYLE?)' % (ng, F.NG)
        # the grid (largest array) streams straight into a device tensor; files load in bounded batches (ex.map is
        # eager), so host RAM peaks at the small arrays + one batch
        gdev = 'cpu' if host_grid else dev
        G = torch.empty((T, F.NCH, 10, 10), dtype=torch.int8, device=gdev)
        Gl = np.empty((T, ng), np.float16); M = np.empty((T, F.NM), np.int8)
        UT = np.empty(K, np.int64); U = np.empty((K, F.NU), np.int16); UL = np.empty(K, np.int64)
        games = []          # (r0, n, is_val, style)
        self.metadata = []

        def ld(f):
            d = np.load(f[0])
            return {k: d[k] for k in d.files}

        r = k = 0
        with ThreadPoolExecutor(threads) as ex:
            for b in range(0, len(files), 4 * threads):
                batch = files[b:b + 4 * threads]
                for (p, ep, m), d in zip(batch, ex.map(ld, batch)):
                    n, u = len(d['mlab']), len(d['ulab'])
                    if (ep, m['seat']) in restyle:
                        so = F.NG0 - F.N_STYLE
                        d['glob'][:, so:so + F.N_STYLE] = 0
                        d['glob'][:, so + restyle[(ep, m['seat'])]] = 1
                        m = dict(m, style=restyle[(ep, m['seat'])])
                    G[r:r + n] = torch.from_numpy(d['grid']).to(gdev); Gl[r:r + n] = d['glob']; M[r:r + n] = d['mlab']
                    UT[k:k + u] = d['ut'] + r; U[k:k + u] = d['units']; UL[k:k + u] = d['ulab']
                    games.append((r, n, ep % 20 == 0, m['style']))
                    self.metadata.append(dict(m, r0=r, n=n))
                    r += n; k += u
        assert r == T and k == K
        counts = np.bincount(UT, minlength=T)
        start = np.cumsum(counts) - counts
        first = np.zeros(T, bool); first[[g[0] for g in games]] = True
        gend = np.empty(T, np.int64)
        for r0, n, _, _ in games:
            gend[r0:r0 + n] = r0 + n
        # a_{t-1}: market buckets (NB = start token), bag of unit ops, each unit's own previous op (NV = none)
        PM = np.empty_like(M); PM[1:] = M[:-1]; PM[first] = F.NB
        bag = np.bincount(UT * F.NV + UL, minlength=T * F.NV).reshape(T, F.NV).astype(np.uint8)
        PBAG = np.zeros_like(bag); PBAG[1:] = bag[:-1]; PBAG[first] = 0
        del bag
        off = np.arange(K) - start[UT]
        prow = np.maximum(UT - 1, 0)
        ok = ~first[UT] & (off < counts[prow])
        PUL = np.full(K, F.NV, np.int64); PUL[ok] = UL[start[prow[ok]] + off[ok]]

        t = lambda a: torch.from_numpy(a).to(dev)  # noqa: E731
        self.G, self.Gl, self.M, self.PM, self.PBAG = G, torch.from_numpy(Gl).to(gdev), t(M.astype(np.int64)), t(PM.astype(np.int64)), t(PBAG)
        self.U, self.UL, self.PUL = t(U), t(UL), t(PUL)
        self.counts, self.start, self.gend = t(counts), t(start), t(gend)
        self.games = games
        self.train_games = [(g[0], g[1]) for g in games if not g[2]]
        self.val_games = [(g[0], g[1]) for g in games if g[2]]
        self.NG, self.dev = ng, dev
        print('loaded %d seat-games, %d turns (%d val), %d units in %.0fs' % (
            len(games), T, sum(n for _, n in self.val_games), K, time.time() - t0), flush=True)

    def units_of(self, rows):
        """unit rows belonging to turn rows (in order) and each unit's position in `rows`"""
        c = self.counts[rows]
        ut = torch.repeat_interleave(torch.arange(len(rows), device=self.dev), c)
        off = torch.arange(int(c.sum()), device=self.dev) - torch.repeat_interleave(torch.cumsum(c, 0) - c, c)
        return ut, torch.repeat_interleave(self.start[rows], c) + off


def epoch_starts(games, L, rng):
    """chunk start rows for one pass (L == 1: every row). Full-length chunks, random phase per game."""
    out = []
    for r0, n in games:
        if L == 1:
            out.append(np.arange(r0, r0 + n))
            continue
        s = np.arange(int(rng.integers(0, L)), n - L + 1, L)
        out.append(r0 + np.unique(np.r_[0, s, n - L]))
    s = np.concatenate(out)
    return s[rng.permutation(len(s))]


def eval_plan(games, L):
    """chunks + score masks reproducing a sliding window: each turn scored once with >= min(t, L/2) turns of context"""
    S, Mk = [], []
    for r0, n in games:
        if L == 1:
            S.append(np.arange(r0, r0 + n)); Mk.append(np.ones((n, 1), bool))
            continue
        assert n >= L
        h, done, s = L // 2, np.zeros(n, bool), 0
        while True:
            se = min(s, n - L)
            m = np.zeros(L, bool); m[0 if se == 0 else h:] = True
            m &= ~done[se:se + L]; done[se:se + L] |= m
            S.append([r0 + se]); Mk.append(m[None])
            if se == n - L:
                break
            s += h
        assert done.all()
    return np.concatenate([np.atleast_1d(x) for x in S]), np.concatenate(Mk)


# ---------------------------------------------------------------- model
def _mlp(i, h, o):
    return nn.Sequential(nn.Linear(i, h), nn.ReLU(), nn.Linear(h, h), nn.ReLU(), nn.Linear(h, o))


def _enc(d, layers, heads):
    layer = nn.TransformerEncoderLayer(d, heads, 4 * d, dropout=0.0, activation='gelu', batch_first=True, norm_first=True)
    return nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)


class Trunk(nn.Module):
    def __init__(self, c, ng):
        super().__init__()
        self.kind = c['trunk']
        self.ecls, self.eocls = nn.Embedding(F.NCLS, 16), nn.Embedding(F.NCLS, 8)
        cin = 16 + 8 + len(NUMCH) + 2
        self.gproj = nn.Linear(ng, 64)
        self.num_idx = [F.CH.index(k) for k, _ in NUMCH]
        self.ocls = F.CH.index('ocls')
        yy, xx = torch.meshgrid(torch.arange(10), torch.arange(10), indexing='ij')
        self.register_buffer('coords', torch.stack([xx, yy]).float() / 9)
        self.register_buffer('scale', torch.tensor([s for _, s in NUMCH], dtype=torch.float32).view(1, -1, 1, 1))
        if self.kind == 'cnn':
            W = c['width']
            self.stem, self.gstem = nn.Conv2d(cin, W, 3, padding=1), nn.Linear(64, W)
            self.blocks = nn.ModuleList([nn.ModuleList([nn.Conv2d(W, W, 3, padding=1), nn.Conv2d(W, W, 3, padding=1)])
                                         for _ in range(c['blocks'])])
        else:
            W = c['d']
            self.tin, self.gtok = nn.Linear(cin, W), nn.Linear(64, W)
            self.pos = nn.Parameter(torch.randn(1, 100, W) * 0.02)
            self.enc, self.ln = _enc(W, c['layers'], c['heads']), nn.LayerNorm(W)
        self.W = W

    def forward(self, grid, glob):
        B = grid.shape[0]
        g = grid.long()
        x = torch.cat([self.ecls(g[:, 0]).permute(0, 3, 1, 2), self.eocls(g[:, self.ocls]).permute(0, 3, 1, 2),
                       grid[:, self.num_idx].float() / self.scale, self.coords.expand(B, 2, 10, 10)], 1)
        gp = Fn.relu(self.gproj(glob.float()))
        if self.kind == 'cnn':
            h = Fn.relu(self.stem(x) + self.gstem(gp)[:, :, None, None])
            for c1, c2 in self.blocks:
                h = Fn.relu(h + c2(Fn.relu(c1(h))))
            return h, h.mean((2, 3)), h.amax((2, 3)), gp
        t = self.tin(x.flatten(2).transpose(1, 2)) + self.pos
        o = self.ln(self.enc(torch.cat([self.gtok(gp)[:, None], t], 1)))
        tiles = o[:, 1:]
        h = tiles.transpose(1, 2).reshape(B, self.W, 10, 10)
        return h, o[:, 0] + tiles.mean(1), tiles.amax(1), gp


class Hist(nn.Module):
    """per-turn summary (+ a_{t-1}) -> context vector, optionally mixed over the last L turns"""

    def __init__(self, c, W):
        super().__init__()
        self.prev, self.temporal, self.d, self.L = c['prev'], c['temporal'], c.get('d_hist', 256), c['L']
        zin = 2 * W + 64
        if self.prev:
            self.pm, self.bag = nn.Embedding(F.NM * (F.NB + 1), 8), nn.Linear(F.NV, 64)
            self.register_buffer('koff', torch.arange(F.NM) * (F.NB + 1))
            zin += F.NM * 8 + 64
        self.z = nn.Sequential(nn.Linear(zin, self.d), nn.GELU(), nn.Linear(self.d, self.d))
        if self.temporal == 'gru':
            self.rnn, self.ln = nn.GRU(self.d, self.d, batch_first=True), nn.LayerNorm(self.d)
        elif self.temporal == 'tf':
            self.pos = nn.Parameter(torch.randn(1, self.L, self.d) * 0.02)
            self.enc, self.ln = _enc(self.d, c['hlayers'], c['hheads']), nn.LayerNorm(self.d)

    def forward(self, pooled, hmax, gp, pm, pbag, N, L):
        z = [pooled, hmax, gp]
        if self.prev:
            z += [self.pm(self.koff + pm).flatten(1), self.bag(torch.log1p(pbag.float()))]
        z = self.z(torch.cat(z, 1))
        if self.temporal == 'none':
            return z
        z = z.view(N, L, self.d)
        if self.temporal == 'gru':
            o = self.rnn(z)[0] + z
        else:
            mask = torch.triu(torch.full((L, L), float('-inf'), device=z.device), 1)
            o = self.enc(z + self.pos[:, :L], mask=mask, is_causal=True)
        return self.ln(o).reshape(N * L, self.d)


class CloneNet(nn.Module):
    def __init__(self, c, ng):
        super().__init__()
        self.c = c
        self.trunk = Trunk(c, ng)
        W = self.trunk.W
        self.hist = Hist(c, W) if (c['prev'] or c['temporal'] != 'none') else None
        Dc = self.hist.d if self.hist else 0
        self.eidx = nn.Embedding(F.MAX_UNITS, 16)
        self.eprev = nn.Embedding(F.NV + 1, 16) if c['prev'] else None
        self.u = _mlp(2 * W + 64 + Dc + 16 + 2 * len(F.ITEMS) + (16 if c['prev'] else 0), 256, F.NV)
        self.m = nn.Sequential(nn.Linear(2 * W + 64 + Dc, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU())
        self.m3 = nn.Linear(256, F.NM * F.NB)
        self.K = c.get('chunk', 1)
        self.mfut = nn.Linear(256, (self.K - 1) * F.NM * F.NB) if self.K > 1 else None

    def heads(self, h, pooled, hmax, gp, ctx, ut, units, pul):
        x, y = units[:, 1].long(), units[:, 2].long()
        inv = units[:, 3:].float()
        zu = [h[ut, :, y, x], pooled[ut], gp[ut]] + ([ctx[ut]] if ctx is not None else []) + \
             [self.eidx(units[:, 0].long().clamp(max=F.MAX_UNITS - 1)), inv / 10, torch.log1p(inv)] + \
             ([self.eprev(pul)] if self.eprev is not None else [])
        ul = self.u(torch.cat(zu, 1))
        hm = self.m(torch.cat([pooled, hmax, gp] + ([ctx] if ctx is not None else []), 1))
        ml = self.m3(hm).view(-1, F.NM, F.NB)
        mf = self.mfut(hm).view(-1, self.K - 1, F.NM, F.NB) if self.mfut is not None else None
        return ul, ml, mf

    def forward(self, grid, glob, pm, pbag, N, L, ut, units, pul):
        h, pooled, hmax, gp = self.trunk(grid, glob)
        ctx = self.hist(pooled, hmax, gp, pm, pbag, N, L) if self.hist is not None else None
        return self.heads(h, pooled, hmax, gp, ctx, ut, units, pul)


# ---------------------------------------------------------------- train / eval
def _run(net, D, starts, L, train):
    rows = (starts[:, None] + torch.arange(L, device=D.dev)).reshape(-1)
    ut, uidx = D.units_of(rows)
    with torch.autocast('cuda' if str(D.dev).startswith('cuda') else 'cpu', torch.bfloat16):
        gr = rows.to(D.G.device)
        ul, ml, mf = net(D.G[gr].to(D.dev, non_blocking=True), D.Gl[gr].to(D.dev, non_blocking=True), D.PM[rows], D.PBAG[rows], len(starts), L, ut, D.U[uidx], D.PUL[uidx])
    return rows, ut, uidx, ul.float(), ml.float(), (mf.float() if mf is not None else None)


def evaluate(net, D, c, turns_per_batch=4096, collect=False):
    L = c['L']
    S, Mk = eval_plan(D.val_games, L)
    S, Mk = torch.from_numpy(S).to(D.dev), torch.from_numpy(Mk).to(D.dev)
    nb = max(1, turns_per_batch // L)
    acc = dict(lu=0.0, lm=0.0, nu=0, cu=0, nm=0, cm=0, nz=0, cz=0, tn=0, tok=0)
    P, T = [], []
    net.eval()
    with torch.no_grad():
        for i in range(0, len(S), nb):
            rows, ut, uidx, ul, ml, _ = _run(net, D, S[i:i + nb], L, False)
            sm = Mk[i:i + nb].reshape(-1)
            us = sm[ut]
            yu, ym = D.UL[uidx][us], D.M[rows][sm]
            ul, ml = ul[us], ml[sm]
            acc['lu'] += Fn.cross_entropy(ul, yu, reduction='sum').item(); acc['nu'] += len(yu)
            acc['cu'] += (ul.argmax(1) == yu).sum().item()
            acc['lm'] += Fn.cross_entropy(ml.reshape(-1, F.NB), ym.reshape(-1), reduction='sum').item() / F.NM
            pm = ml.argmax(2)
            acc['cm'] += (pm == ym).sum().item(); acc['nm'] += ym.numel()
            nz = ym > 0
            acc['nz'] += nz.sum().item(); acc['cz'] += ((pm == ym) & nz).sum().item()
            acc['tok'] += (pm == ym).all(1).sum().item(); acc['tn'] += len(ym)
            if collect:
                P.append((1 - torch.softmax(ml, 2)[:, :, 0]).cpu()); T.append((ym > 0).cpu())
    net.train()
    ev = dict(lu=acc['lu'] / acc['nu'], lm=acc['lm'] / acc['tn'], uacc=acc['cu'] / acc['nu'], macc=acc['cm'] / acc['nm'],
              mnz=acc['cz'] / max(acc['nz'], 1), mturn=acc['tok'] / acc['tn'])
    if collect:
        return ev, torch.cat(P).numpy(), torch.cat(T).numpy()
    return ev


def calibrate(P, T):
    """per market key: threshold on P(count>0) so the held-out positive rate equals the demonstrators' (as calib.py)"""
    tau = []
    for k in range(F.NM):
        r = T[:, k].mean()
        tau.append(float(np.quantile(P[:, k], 1 - r)) if r > 0 else 0.5)
    return tau


def train_arm(D, name, c, out_dir, epochs=12, batch_turns=1024, log_every=500, eval_turns=4096):
    """trains one arm, checkpointing every epoch to out_dir/name.ckpt (resumes from it); returns the result dict"""
    os.makedirs(out_dir, exist_ok=True)
    res_path, ck_path = os.path.join(out_dir, name + '.json'), os.path.join(out_dir, name + '.ckpt')
    if os.path.exists(res_path):
        print(name, 'already done:', res_path)
        return json.load(open(res_path))
    logf = open(os.path.join(out_dir, name + '.log'), 'a', buffering=1)

    def say(*a):
        s = ' '.join(map(str, a)); print(s, flush=True); logf.write(s + '\n')

    torch.manual_seed(0)
    epochs = c.get('epochs', epochs)
    L = c['L']
    N = max(1, batch_turns // L)
    net = CloneNet(c, D.NG).to(D.dev)
    plan = [epoch_starts(D.train_games, L, np.random.default_rng(1000 + e)) for e in range(epochs)]
    steps = [math.ceil(len(p) / N) for p in plan]
    opt = torch.optim.AdamW(net.parameters(), lr=c['lr'], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=c['lr'], total_steps=sum(steps), pct_start=0.05)
    hist, ep0 = [], 0
    if os.path.exists(ck_path):
        ck = torch.load(ck_path, map_location=D.dev, weights_only=False)
        net.load_state_dict(ck['net']); opt.load_state_dict(ck['opt']); sched.load_state_dict(ck['sched'])
        hist, ep0 = ck['hist'], ck['epoch'] + 1
        say('resumed', name, 'at epoch', ep0)
    elif c.get('init'):
        init = os.path.join(out_dir, c['init'] + '.pt')
        assert os.path.exists(init), 'train %s first (%s missing)' % (c['init'], init)
        net.load_state_dict(torch.load(init, map_location=D.dev, weights_only=False)['net'])
        say('init from', init)
    say('arm', name, json.dumps(c), 'params %.2fM' % (sum(p.numel() for p in net.parameters()) / 1e6),
        'chunks/batch', N, 'steps/epoch', steps[0])
    t0 = time.time()
    for ep in range(ep0, epochs):
        S = torch.from_numpy(plan[ep]).to(D.dev)
        su = sm = sf = 0.0
        te = time.time()
        for i in range(steps[ep]):
            rows, ut, uidx, ul, ml, mf = _run(net, D, S[i * N:(i + 1) * N], L, True)
            lu = Fn.cross_entropy(ul, D.UL[uidx], label_smoothing=0.02)
            lm = Fn.cross_entropy(ml.reshape(-1, F.NB), D.M[rows].reshape(-1), label_smoothing=0.02)
            loss = lu + 0.5 * lm
            if mf is not None:          # ACT-style: market buckets of t+1..t+K-1 (inside the same game)
                j = torch.arange(1, net.K, device=D.dev)
                fr = rows[:, None] + j
                ok = fr < D.gend[rows][:, None]
                tgt = D.M[fr.clamp(max=len(D.M) - 1)]
                lf = Fn.cross_entropy(mf[ok].reshape(-1, F.NB), tgt[ok].reshape(-1), label_smoothing=0.02)
                loss = loss + 0.25 * lf
                sf += lf.item()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step(); sched.step()
            su += lu.item(); sm += lm.item()
            if log_every and (i + 1) % log_every == 0:
                say('  %s ep %d %d/%d lu %.4f lm %.4f  %.0f turns/s' % (
                    name, ep, i + 1, steps[ep], su / (i + 1), sm / (i + 1), (i + 1) * N * L / (time.time() - te)))
        ev = evaluate(net, D, c, turns_per_batch=eval_turns)
        torch.cuda.empty_cache()     # eval activations left in the cache pushed a 12 GB card into WDDM paging (25x slower)
        hist.append(dict(epoch=ep, train_lu=su / steps[ep], train_lm=sm / steps[ep], train_lf=sf / steps[ep], **ev,
                         sec=time.time() - t0))
        say('%s ep %d  train lu %.4f lm %.4f  val %s  %.0fs' % (
            name, ep, su / steps[ep], sm / steps[ep], ' '.join('%s %.4f' % kv for kv in ev.items()), time.time() - t0))
        torch.save(dict(net=net.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), hist=hist, epoch=ep),
                   ck_path)
    ev, P, T = evaluate(net, D, c, turns_per_batch=eval_turns, collect=True)
    tau = calibrate(P, T)
    torch.save(dict(cfg=c, ng=D.NG, tau=tau, net=net.state_dict()), os.path.join(out_dir, name + '.pt'))
    res = dict(name=name, cfg=c, final=ev, hist=hist, tau=tau,
               params=sum(p.numel() for p in net.parameters()))
    json.dump(res, open(res_path, 'w'), indent=1)
    say('done', name, 'tau', ' '.join('%s=%.3f' % kt for kt in zip(F.MKEYS, tau)))
    return res


# ---------------------------------------------------------------- closed-loop agent
class SeqAgent:
    """torch agent with per-player history; decoding = src/agent.py (MASK=1, calibrated TAU, SELL clamp, dump)"""
    DUMP_FROM = 714

    def __init__(self, pt_path, device='cpu', style=0):
        import agent as A          # src/agent.py: legal() op mask
        self.A = A
        blob = torch.load(pt_path, map_location=device, weights_only=False)
        self.c, self.tau, self.style, self.dev = blob['cfg'], np.array(blob['tau']), style, device
        self.net = CloneNet(self.c, blob['ng']).to(device).eval()
        self.net.load_state_dict(blob['net'])
        self.mem = {}
        self.errors = 0

    def __call__(self, obs, config=None):
        try:
            with torch.no_grad():
                return self.act(obs)
        except Exception:
            self.errors += 1
            if self.errors <= 3:
                traceback.print_exc()
            return {'farmer': ['PASS'], 'hands': [], 'market': []}

    def act(self, obs):
        me, step = int(obs['player']), int(obs.get('step', 0) or 0)
        m = self.mem.get(me)
        if m is None or step <= m['last']:
            m = self.mem[me] = dict(last=-1, win=[], pm=np.full(F.NM, F.NB), bag=np.zeros(F.NV), tok=[])
        m['last'] = step
        grid, g, units = F.encode(obs, self.style)
        t = lambda a, dt: torch.as_tensor(np.asarray(a), dtype=dt, device=self.dev)  # noqa: E731
        h, pooled, hmax, gp = self.net.trunk(t(grid, torch.int8)[None], t(g, torch.float32)[None])
        ctx = None
        if self.net.hist is not None:
            m['win'].append((pooled, hmax, gp, t(m['pm'], torch.long)[None], t(m['bag'], torch.float32)[None]))
            m['win'] = m['win'][-self.c['L']:]
            cols = [torch.cat(x) for x in zip(*m['win'])]
            ctx = self.net.hist(*cols, 1, len(m['win']))[-1:]
        pul = [m['tok'][i] if i < len(m['tok']) else F.NV for i in range(len(units))]
        ut = torch.zeros(len(units), dtype=torch.long, device=self.dev)
        ul, ml, _ = self.net.heads(h, pooled, hmax, gp, ctx, ut, t(units, torch.long), t(pul, torch.long))
        ul, ml = ul.float().cpu().numpy(), ml[0].float().cpu().numpy()

        farm = obs['farms'][me]
        invs = obs['private'].get('inventories') or []
        seeds_left = dict(obs['private'].get('seeds') or {})
        pos = [tuple(farm['farmer'])] + [tuple(p) for p in (farm.get('hands') or [])]
        acts = []
        for u, p in enumerate(pos):
            inv = invs[u] if u < len(invs) else {}
            logit = ul[u].copy()
            logit[~self.A.legal(obs, u, p, inv, seeds_left)] = -1e9
            a = F.token_action(int(logit.argmax()), inv)
            if a[0] == 'PLANT':
                if seeds_left.get(a[1], 0) > 0:
                    seeds_left[a[1]] -= 1
                else:
                    a = ['PASS']
            acts.append(a)
        shed = dict(obs['private'].get('shed') or {})
        for u, a in enumerate(acts):      # goods delivered this turn can be sold this turn
            if tuple(pos[u]) not in F.SHED:
                continue
            inv = invs[u] if u < len(invs) else {}
            if a[0] == 'DROP':
                for it, n in (inv or {}).items():
                    shed[it] = shed.get(it, 0) + n
            elif a[0] == 'PLACE' and a[1] in F.PRODUCTS:
                shed[a[1]] = shed.get(a[1], 0) + min(int(a[2]), (inv or {}).get(a[1], 0))
        if step >= self.DUMP_FROM:
            market = [['SELL', p, int(shed[p])] for p in F.PRODUCTS if (shed.get(p, 0) or 0) > 0][:10]
        else:
            e = np.exp(ml - ml.max(1, keepdims=True))
            pr = e / e.sum(1, keepdims=True)
            cls = np.where(1 - pr[:, 0] > self.tau, 1 + pr[:, 1:].argmax(1), 0)
            market = F.market_orders(cls, shed)
        m['tok'] = [F.unit_token(a) for a in acts]
        m['bag'] = np.bincount(m['tok'], minlength=F.NV).astype(np.float32)
        m['pm'] = F.market_labels(market).astype(np.int64)
        return {'farmer': acts[0], 'hands': acts[1:], 'market': market}


def play(job):
    """one game in a worker process: job = (arm, pt_path, opp_name, opp_path, seed, seat[, style]); style = the
    style slot the clone plays as (default 0 = DSM)"""
    arm, pt, oname, opath, seed, seat = job[:6]
    style = job[6] if len(job) > 6 else 0
    torch.set_num_threads(1)
    import contextlib
    import io
    from kaggle_environments import make
    try:
        ag = SeqAgent(pt, style=style)

        def fn(obs, config):
            return ag(obs, config)

        # load the opponent file ourselves: a path handed to env.run played every turn as PASS on Colab
        # (opponent ~$20). Call the build's inner act() so its exceptions are counted, not swallowed.
        from kaggle_environments.agent import get_last_callable
        with open(opath, encoding='utf-8') as f:
            ocall = get_last_callable(f.read())
        oact = ocall.__globals__.get('act')
        oerr = [0]

        def ofn(obs, config):
            try:
                return oact(obs) if oact is not None else ocall(obs, config)
            except Exception:
                oerr[0] += 1
                if oerr[0] <= 2:
                    traceback.print_exc()
                return {'farmer': ['PASS'], 'hands': [], 'market': []}

        # actTimeout is 1 s + 60 s overage: under CPU load an agent silently runs out of overage and every later action
        # becomes a no-op (status still DONE) -> opponents ended at ~$20. Local games get no deadline; our agent's own
        # per-turn time is recorded (ms_max / ms_mean) to check the real 1 s budget separately.
        times = []

        def tfn(obs, config):
            t = time.perf_counter()
            a = fn(obs, config)
            times.append(time.perf_counter() - t)
            return a

        env = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': seed, 'actTimeout': 1000,
                                                   'runTimeout': 10 ** 7}, debug=False)
        with contextlib.redirect_stdout(io.StringIO()):
            env.run([tfn, ofn] if seat == 0 else [ofn, tfn])
        last = env.steps[-1]
        r = [float(last[0].reward or 0), float(last[1].reward or 0)]
        return dict(arm=arm, opp=oname, seed=seed, seat=seat, me=r[seat], them=r[1 - seat],
                    status=[last[0].status, last[1].status], errors=ag.errors, opp_errors=oerr[0],
                    ms_max=round(1000 * max(times), 1), ms_mean=round(1000 * sum(times) / len(times), 1))
    except Exception:
        return dict(arm=arm, opp=oname, seed=seed, seat=seat, error=traceback.format_exc()[-1500:])
