"""Finalize an arm from its last epoch checkpoint (training stopped early): held-out eval, calibrated TAU, .pt + .json
exactly as s67tx.train_arm writes them.

    python experiments/sub67_seqbc/finalize_ckpt.py ARM
"""
import json
import os
import sys

import torch

from run_local import RUNS, S67, say
import s67tx as X

name = sys.argv[1]
c = X.ARMS[name]
ck = torch.load(os.path.join(RUNS, name + '.ckpt'), map_location='cuda', weights_only=False)
D = X.Data(os.path.join(S67, 'data4'), dev='cuda', styles=set(c['styles']) if c.get('styles') else None, threads=8)
net = X.CloneNet(c, D.NG).cuda()
net.load_state_dict(ck['net'])
ev, P, T = X.evaluate(net, D, c, turns_per_batch=1024, collect=True)
tau = X.calibrate(P, T)
torch.save(dict(cfg=c, ng=D.NG, tau=tau, net=net.state_dict()), os.path.join(RUNS, name + '.pt'))
res = dict(name=name, cfg=c, final=ev, hist=ck['hist'], tau=tau, params=sum(p.numel() for p in net.parameters()),
           stopped_after_epoch=ck['epoch'])
json.dump(res, open(os.path.join(RUNS, name + '.json'), 'w'), indent=1)
say('finalized %s from epoch %d ckpt' % (name, ck['epoch']), json.dumps({k: round(v, 4) for k, v in ev.items()}))
