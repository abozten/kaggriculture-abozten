"""Numpy forward pass of tools/train.py Net (weights from models/NAME.npz). Keep in sync with train.py."""
import numpy as np

import feat as F

NUM = [(F.CH.index(c), s) for c, s in [('age', 31), ('yield', 15), ('done', 1), ('miss', 3), ('boost', 1), ('left', 3),
                                       ('care', 15), ('ripe', 1), ('wait', 15), ('units', 15), ('shed', 1), ('window', 1)]]
_YY, _XX = np.meshgrid(np.arange(10), np.arange(10), indexing='ij')
COORDS = np.stack([_XX, _YY]).astype(np.float32) / 9


def relu(x):
    return np.maximum(x, 0)


def conv3(x, w, b):
    """x [C,10,10], w [O,C,3,3] -> [O,10,10] (zero padding 1)"""
    C = x.shape[0]
    xp = np.zeros((C, 12, 12), np.float32)
    xp[:, 1:11, 1:11] = x
    cols = np.empty((C, 3, 3, 100), np.float32)
    for dy in range(3):
        for dx in range(3):
            cols[:, dy, dx] = xp[:, dy:dy + 10, dx:dx + 10].reshape(C, 100)
    out = w.reshape(w.shape[0], -1) @ cols.reshape(C * 9, 100)
    return (out + b[:, None]).reshape(-1, 10, 10)


class NpNet:
    def __init__(self, W):
        self.W = {k: np.asarray(v, np.float32) for k, v in W.items()}
        self.nblocks = len({k.split('.')[1] for k in W if k.startswith('blocks.')})

    def lin(self, name, x):
        return x @ self.W[name + '.weight'].T + self.W[name + '.bias']

    def forward(self, grid, glob, units):
        W = self.W
        g = grid.astype(np.int64)
        x = np.concatenate([W['ecls.weight'][g[0]].transpose(2, 0, 1),
                            W['eocls.weight'][g[F.CH.index('ocls')]].transpose(2, 0, 1),
                            np.stack([grid[i].astype(np.float32) / s for i, s in NUM]), COORDS], 0)
        gp = relu(self.lin('gproj', glob.astype(np.float32)))
        h = relu(conv3(x, W['stem.weight'], W['stem.bias']) + self.lin('gstem', gp)[:, None, None])
        for i in range(self.nblocks):
            a = relu(conv3(h, W['blocks.%d.0.weight' % i], W['blocks.%d.0.bias' % i]))
            h = relu(h + conv3(a, W['blocks.%d.1.weight' % i], W['blocks.%d.1.bias' % i]))
        pooled = h.mean((1, 2))
        # units
        xs, ys = units[:, 1].astype(np.int64), units[:, 2].astype(np.int64)
        at = h[:, ys, xs].T
        inv = units[:, 3:].astype(np.float32)
        n = len(units)
        z = np.concatenate([at, np.repeat(pooled[None], n, 0), np.repeat(gp[None], n, 0),
                            W['eidx.weight'][units[:, 0].astype(np.int64)], inv / 10, np.log1p(inv)], 1)
        ul = self.lin('u3', relu(self.lin('u2', relu(self.lin('u1', z)))))
        zm = np.concatenate([pooled, h.max((1, 2)), gp])
        ml = self.lin('m3', relu(self.lin('m2', relu(self.lin('m1', zm))))).reshape(F.NM, F.NB)
        return ul, ml
