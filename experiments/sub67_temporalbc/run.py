"""Local, bounded causal-history experiment on the frozen worker-ViT encoder."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
import torch
from torch import nn
from torch.nn import functional as fn

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'sub67_entitybc'
sys.path.insert(0, str(SRC))
os.environ['S67_SRC'] = str(SRC / 'src')
import entity_bc as X  # noqa: E402

PARENT = SRC / 'worker_tokens' / '1bd911a1879498de' / 'worker_vit.pt'
DATA = HERE.parent / 'sub67_seqbc' / 'kagg_s67' / 'data4.zip'
OUT = HERE / 'run_worker_temporal_v1'
WINDOW = 64
WIDTH = 128


def sha(path):
    return X.digest(path)


def select_games():
    """Disjoint episode splits; random games stratified by style, fixed seed."""
    with zipfile.ZipFile(DATA) as z:
        idx = [json.loads(line) for line in z.read('data4/index.jsonl').splitlines()]
    groups = {'train': {}, 'cal': {}, 'val': {}}
    for m in idx:
        if not m['ok']:
            continue
        phase = 'cal' if m['ep'] % 40 == 0 else 'val' if m['ep'] % 40 == 20 else 'train'
        groups[phase].setdefault(m['style'], []).append(m)
    rng = np.random.default_rng(20260930)
    chosen = []
    # 192 train seat-games, of which 48 are DSM. Keep every other available style represented.
    for style, rows in sorted(groups['train'].items()):
        quota = 48 if style == 0 else 6
        chosen.extend([rows[int(i)] for i in rng.choice(len(rows), min(quota, len(rows)), replace=False)])
    for phase in ('cal', 'val'):
        rows = groups[phase][0]
        chosen.extend([rows[int(i)] for i in rng.choice(len(rows), min(16, len(rows)), replace=False)])
    chosen.sort(key=lambda m: (m['ep'], m['seat']))
    return chosen


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    chosen = select_games()
    manifest = dict(parent_sha256=sha(PARENT), data_sha256=sha(DATA),
                    selected=[(m['ep'], m['seat'], m['style']) for m in chosen],
                    window=WINDOW, width=WIDTH, recipe='worker_temporal_v1')
    X.guard_manifest(OUT / 'manifest.json', manifest)
    root = OUT / 'selected_data'
    marker = root / 'index.jsonl'
    if not marker.exists():
        root.mkdir(exist_ok=True)
        with zipfile.ZipFile(DATA) as z:
            for i, m in enumerate(chosen, 1):
                name = f"{m['ep']}_{m['seat']}.npz"
                dest = root / name
                with z.open('data4/' + name) as src, dest.open('wb') as dst:
                    while block := src.read(1024 * 1024):
                        dst.write(block)
                if i % 64 == 0:
                    print('extract', i, len(chosen), flush=True)
        X.atomic_json(root / 'selection.json', chosen)
        marker.write_text(''.join(json.dumps(m) + '\n' for m in chosen), encoding='utf-8')
    return root


def cache():
    cp = OUT / 'features.pt'
    if cp.exists():
        print('loading frozen features', flush=True)
        return torch.load(cp, map_location='cpu', weights_only=True)
    root = prepare()
    d = X.Data(str(root), dev='cuda', target_style=0, threads=2, host_grid=True)
    blob = torch.load(PARENT, map_location='cpu', weights_only=False)
    assert blob['cfg']['entities'] and not blob['cfg']['hybrid'] and blob['ng'] == d.NG
    net = X.Model(blob['cfg'], blob['ng']).cuda().eval()
    net.load_state_dict(blob['net'])
    T, K = len(d.G), len(d.U)
    A = torch.empty((K, 256), dtype=torch.float16)
    S = torch.empty((T, 576), dtype=torch.float16)
    t0 = time.time()
    with torch.no_grad():
        for r in range(0, T, 64):
            rows = torch.arange(r, min(r + 64, T), device='cuda')
            ut, ix = d.units_of(rows)
            at, pooled, hmax, gp = net.trunk(d.G[rows.cpu()].cuda(), d.Gl[rows.cpu()].cuda(), ut, d.U[ix])
            A[ix.cpu()] = at.cpu().half()
            S[rows.cpu()] = torch.cat([pooled, hmax, gp], 1).cpu().half()
            if r % 8192 < 64:
                elapsed = time.time() - t0
                print(f'encode {r + len(rows)}/{T}; {r / max(elapsed,1):.0f} turns/s', flush=True)
    result = dict(A=A, S=S, U=d.U.cpu().short(), UL=d.UL.cpu().short(), M=d.M.cpu().char(),
                  counts=d.counts.cpu().short(), start=d.start.cpu(),
                  train_games=d.train_games, cal_games=d.cal_games, val_games=d.val_games,
                  metadata=d.metadata)
    X.atomic_torch(cp, result)
    print('cached frozen features', T, 'turns', K, 'units in', round(time.time()-t0), 's', flush=True)
    return result


class Heads(nn.Module):
    def __init__(self, parent, temporal):
        super().__init__()
        self.temporal = temporal
        self.eidx = nn.Embedding(X.F.MAX_UNITS, 16)
        self.u = X.B._mlp(2 * 256 + 64 + 16 + 2 * len(X.F.ITEMS), 256, X.F.NV)
        self.m = nn.Sequential(nn.Linear(576, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU())
        self.m3 = nn.Linear(256, X.F.NM * X.F.NB)
        self.eidx.load_state_dict({'weight': parent['eidx.weight']})
        for group in ('u', 'm', 'm3'):
            getattr(self, group).load_state_dict({k[len(group)+1:]: v for k, v in parent.items() if k.startswith(group+'.')})
        if temporal:
            self.inp = nn.Linear(576, WIDTH)
            self.pos = nn.Parameter(torch.randn(1, WINDOW, WIDTH) * .02)
            self.valid = nn.Embedding(2, WIDTH)
            layer = nn.TransformerEncoderLayer(WIDTH, 4, WIDTH*4, dropout=0., activation='gelu', batch_first=True, norm_first=True)
            self.enc = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
            self.ln = nn.LayerNorm(WIDTH)
            self.uc = nn.Linear(WIDTH, 256, bias=False)
            self.mc = nn.Linear(WIDTH, 256, bias=False)
            nn.init.zeros_(self.uc.weight); nn.init.zeros_(self.mc.weight)
        self.register_buffer('offset', torch.arange(WINDOW-1, -1, -1), persistent=False)
        self.register_buffer('mask', torch.triu(torch.full((WINDOW, WINDOW), float('-inf')), 1), persistent=False)

    def forward(self, rows, data):
        dev = rows.device
        S, A, U, UL, M, counts, start, game0 = (data[k] for k in ('S','A','U','UL','M','counts','start','game0'))
        summary = S[rows].float()
        c = counts[rows].long()
        ut = torch.repeat_interleave(torch.arange(len(rows), device=dev), c)
        off = torch.arange(int(c.sum()), device=dev) - torch.repeat_interleave(torch.cumsum(c,0)-c,c)
        ix = torch.repeat_interleave(start[rows], c) + off
        units = U[ix]
        inv = units[:, 3:].float()
        z = torch.cat([A[ix].float(), summary[ut,:256], summary[ut,512:],
                       self.eidx(units[:,0].long().clamp(max=X.F.MAX_UNITS-1)),
                       inv/10, torch.log1p(inv)], 1)
        if self.temporal:
            hidx = rows[:,None] - self.offset
            valid = hidx >= game0[rows,None]
            hist = S[hidx.clamp(min=0)].float() * valid[...,None]
            seq = self.inp(hist) + self.pos + self.valid(valid.long())
            context = self.ln(self.enc(seq, mask=self.mask, is_causal=True)[:,-1])
            uh = fn.relu(self.u[0](z) + self.uc(context[ut]))
            mh = fn.relu(self.m[0](summary) + self.mc(context))
        else:
            uh = fn.relu(self.u[0](z)); mh = fn.relu(self.m[0](summary))
        ul = self.u[4](fn.relu(self.u[2](uh)))
        ml = self.m3(self.m[3](fn.relu(self.m[2](mh)))).reshape(-1,X.F.NM,X.F.NB)
        return ul, ml, UL[ix].long(), M[rows].long()


def to_gpu(cache):
    game0 = torch.empty(len(cache['S']), dtype=torch.long)
    for key in ('train_games','cal_games','val_games'):
        for r, n in cache[key]:
            game0[r:r+n] = r
    return {k: v.cuda() for k,v in cache.items() if isinstance(v,torch.Tensor)} | {'game0':game0.cuda()}


def score(net, data, rows, batch=64):
    net.eval()
    sums = np.zeros(10, np.float64)
    with torch.no_grad():
        for chunk in rows.split(batch):
            with torch.autocast('cuda', dtype=torch.bfloat16):
                ul, ml, yu, ym = net(chunk,data)
            ul, ml = ul.float(), ml.float()
            pm = ml.argmax(2)
            nz = ym>0
            sums += [fn.cross_entropy(ul,yu,reduction='sum').item(),
                     fn.cross_entropy(ml.reshape(-1,X.F.NB),ym.reshape(-1),reduction='sum').item()/X.F.NM,
                     len(yu),len(ym),(ul.argmax(1)==yu).sum().item(),(pm==ym).sum().item(),
                     ym.numel(),nz.sum().item(),((pm==ym)&nz).sum().item(),(pm==ym).all(1).sum().item()]
    lu,lm,nu,nt,cu,cm,nm,nz,cz,tok=sums
    return dict(lu=lu/nu,lm=lm/nt,uacc=cu/nu,macc=cm/nm,mnz=cz/nz,mturn=tok/nt)


def rows_of(games):
    return np.concatenate([np.arange(r,r+n) for r,n in games])


def train(cache, epochs=2, samples=50000, batch=64):
    data=to_gpu(cache)
    parent=torch.load(PARENT,map_location='cpu',weights_only=False)
    trainrows=rows_of(cache['train_games'])
    valrows=rows_of(cache['val_games'])
    rng=np.random.default_rng(99173)
    val=torch.tensor(rng.choice(valrows,min(4096,len(valrows)),replace=False),device='cuda')
    # The two arms must receive exactly the same examples in the same order.
    orders=[torch.tensor(rng.choice(trainrows,samples,replace=False),device='cuda') for _ in range(epochs)]
    base=Heads(parent['net'],False).cuda().eval()
    print('parent',json.dumps(score(base,data,val)),flush=True)
    for name, temporal in [('stateless',False),('temporal',True)]:
        path=OUT/(name+'.pt')
        if path.exists():
            print(name,'complete',flush=True)
            continue
        torch.manual_seed(517)
        net=Heads(parent['net'],temporal).cuda()
        opt=torch.optim.AdamW(net.parameters(),lr=1e-4,weight_decay=1e-4)
        steps=math.ceil(samples/batch)*epochs
        sched=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=1e-4,total_steps=steps,pct_start=.05)
        hist=[]
        for ep in range(epochs):
            net.train();t0=time.time();losses=[]
            order=orders[ep]
            for i,chunk in enumerate(order.split(batch),1):
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    ul,ml,yu,ym=net(chunk,data)
                    loss=fn.cross_entropy(ul.float(),yu,label_smoothing=.02)+.5*fn.cross_entropy(ml.float().reshape(-1,X.F.NB),ym.reshape(-1),label_smoothing=.02)
                opt.zero_grad(set_to_none=True);loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(),1.)
                opt.step();sched.step();losses.append(loss.item())
                if i%200==0:
                    elapsed=time.time()-t0
                    print(name,ep+1,i,'/',math.ceil(samples/batch),'step/s',round(i/elapsed,2),'ETA_min',round((math.ceil(samples/batch)-i)/(i/elapsed)/60,1),flush=True)
            ev=score(net,data,val)
            row=dict(epoch=ep+1,train_loss=float(np.mean(losses)),seconds=time.time()-t0,**ev)
            hist.append(row);print(name,json.dumps(row),flush=True)
            X.atomic_torch(OUT/(name+'.ckpt'),dict(state=net.state_dict(),optimizer=opt.state_dict(),schedule=sched.state_dict(),hist=hist))
        X.atomic_torch(path,dict(state=net.cpu().state_dict(),temporal=temporal,parent_sha256=sha(PARENT),hist=hist,validation_rows=val.cpu().numpy()))
    report={'parent':score(base,data,val)}
    for name in ('stateless','temporal'):
        blob=torch.load(OUT/(name+'.pt'),map_location='cpu',weights_only=False)
        net=Heads(parent['net'],blob['temporal']).cuda().eval();net.load_state_dict(blob['state'])
        report[name]=score(net,data,val)
    X.atomic_json(OUT/'report.json',report)
    print('FINAL',json.dumps(report),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--epochs',type=int,default=2);p.add_argument('--samples',type=int,default=50000)
    a=p.parse_args();print('parent',PARENT,'data',DATA,'device',torch.cuda.get_device_name(),flush=True)
    train(cache(),epochs=a.epochs,samples=a.samples)
