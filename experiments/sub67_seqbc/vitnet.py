"""Numpy forward pass of the s67tx 'vit' arm (per-turn transformer trunk, no history). Same interface as src/net.py
NpNet: forward(grid, glob, units) -> (unit logits [n, NV], market logits [NM, NB]). Keep in sync with s67tx.Trunk/CloneNet.
Weights: the CloneNet state_dict ('trunk.*', 'u.*', 'm.*', 'm3.*', 'eidx.*') as float arrays.
"""
import numpy as np

import feat as F

NUM = [(F.CH.index(c), s) for c, s in [('age', 31), ('yield', 15), ('done', 1), ('miss', 3), ('boost', 1), ('left', 3),
                                       ('care', 15), ('ripe', 1), ('wait', 15), ('units', 15), ('shed', 1), ('window', 1)]]
_YY, _XX = np.meshgrid(np.arange(10), np.arange(10), indexing='ij')
COORDS = np.stack([_XX, _YY]).astype(np.float32) / 9


def relu(x):
    return np.maximum(x, 0)


def erf(x):
    # Abramowitz & Stegun 7.1.26 (|err| < 1.5e-7); no scipy dependency
    s = np.sign(x)
    a = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * a)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-a * a)
    return s * y


def gelu(x):
    return 0.5 * x * (1.0 + erf(x / np.sqrt(2.0)))


def layernorm(x, w, b, eps=1e-5):
    mu = x.mean(-1, keepdims=True)
    var = ((x - mu) ** 2).mean(-1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps) * w + b


class NpNet:
    def __init__(self, W):
        self.W = {k: np.asarray(v, np.float32) for k, v in W.items()}
        self.nlayers = len({k.split('.')[3] for k in W if k.startswith('trunk.enc.layers.')})
        self.d = self.W['trunk.pos'].shape[-1]
        self.heads = int(self.W.get('heads', np.array(8)))

    def lin(self, name, x):
        return x @ self.W[name + '.weight'].T + self.W[name + '.bias']

    def layer(self, x, i):
        W, p = self.W, 'trunk.enc.layers.%d.' % i
        n, d, H = x.shape[0], self.d, self.heads
        h = layernorm(x, W[p + 'norm1.weight'], W[p + 'norm1.bias'])
        qkv = h @ W[p + 'self_attn.in_proj_weight'].T + W[p + 'self_attn.in_proj_bias']
        q, k, v = (qkv[:, j * d:(j + 1) * d].reshape(n, H, d // H).transpose(1, 0, 2) for j in range(3))
        a = q @ k.transpose(0, 2, 1) / np.sqrt(d // H)
        a = np.exp(a - a.max(-1, keepdims=True))
        a /= a.sum(-1, keepdims=True)
        o = (a @ v).transpose(1, 0, 2).reshape(n, d)
        x = x + self.lin(p + 'self_attn.out_proj', o)
        h = layernorm(x, W[p + 'norm2.weight'], W[p + 'norm2.bias'])
        return x + self.lin(p + 'linear2', gelu(self.lin(p + 'linear1', h)))

    def forward(self, grid, glob, units):
        W = self.W
        g = grid.astype(np.int64)
        x = np.concatenate([W['trunk.ecls.weight'][g[0]].transpose(2, 0, 1),
                            W['trunk.eocls.weight'][g[F.CH.index('ocls')]].transpose(2, 0, 1),
                            np.stack([grid[i].astype(np.float32) / s for i, s in NUM]), COORDS], 0)
        gp = relu(self.lin('trunk.gproj', glob.astype(np.float32)))
        t = self.lin('trunk.tin', x.reshape(x.shape[0], 100).T) + W['trunk.pos'][0]
        o = np.concatenate([self.lin('trunk.gtok', gp)[None], t], 0)
        for i in range(self.nlayers):
            o = self.layer(o, i)
        o = layernorm(o, W['trunk.ln.weight'], W['trunk.ln.bias'])
        tiles = o[1:]                                   # [100, d], row = y * 10 + x
        pooled, hmax = o[0] + tiles.mean(0), tiles.max(0)
        xs, ys = units[:, 1].astype(np.int64), units[:, 2].astype(np.int64)
        inv = units[:, 3:].astype(np.float32)
        n = len(units)
        z = np.concatenate([tiles[ys * 10 + xs], np.repeat(pooled[None], n, 0), np.repeat(gp[None], n, 0),
                            W['eidx.weight'][np.minimum(units[:, 0].astype(np.int64), F.MAX_UNITS - 1)],
                            inv / 10, np.log1p(inv)], 1)
        ul = self.lin('u.4', relu(self.lin('u.2', relu(self.lin('u.0', z)))))
        zm = np.concatenate([pooled, hmax, gp])
        ml = self.lin('m3', relu(self.lin('m.2', relu(self.lin('m.0', zm))))).reshape(F.NM, F.NB)
        return ul, ml
