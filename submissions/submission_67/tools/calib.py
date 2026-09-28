"""Calibrate market thresholds for a saved model (models/SRC.pt) and save a snapshot as models/DST.{npz,json}.
    [S67_DATA=data2] python submissions/submission_67/tools/calib.py SRC DST [width=128] [blocks=6]"""
import json, os, shutil, sys
import numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); S67 = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(S67, 'src'))
import train as T  # noqa: E402

src, dst = sys.argv[1], sys.argv[2]
width = int(sys.argv[3]) if len(sys.argv) > 3 else 128
blocks = int(sys.argv[4]) if len(sys.argv) > 4 else 6
M = os.path.join(S67, 'models')
sd = torch.load(os.path.join(M, src + '.pt'))
_ng = sd['gproj.weight'].shape[1]
if _ng != T.F.NG:                                # older layouts: v1 144 (no EXTRA, 16 styles), v2/v3 168 (16 styles)
    T.F.EXTRA = int(_ng != 144); T.F.N_STYLE = 16
    T.F.NG0 = 24 + 30 + 6 + 4 + 3 + 2 * len(T.F.ITEMS) + len(T.F.CROPS) + 2 * len(T.F.PRODUCTS) + len(T.F.SHOPS) + 3 + 3 + 16
    T.F.NG = T.F.NG0 + (2 * len(T.F.ITEMS) if T.F.EXTRA else 0)
net = T.Net(width, blocks).cuda()
net.load_state_dict(sd)
G, Gl, Mk, UT, U, UL, split, n = T.load()
G, Gl, Mk = torch.from_numpy(G).cuda(), torch.from_numpy(Gl).cuda(), torch.from_numpy(Mk).long().cuda()
va = torch.nonzero(torch.from_numpy(split).cuda()).squeeze(1)
tau = T.calibrate(net, G, Gl, Mk, va, None, None, None)
T.export(net, os.path.join(M, dst + '.npz'))
json.dump(dict(tau=tau), open(os.path.join(M, dst + '.json'), 'w'))
print('saved', dst)
