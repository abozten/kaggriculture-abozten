"""Bounded team BC ablations; external teacher worlds are never used for selection."""
import argparse
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EBC = ROOT / 'experiments/sub67_entitybc'
os.environ['S67_SRC'] = str(EBC / 'src')
os.environ['S67_NSTYLE'] = '32'
os.environ['S67_OPP_DETAIL'] = '0'
sys.path.insert(0, str(EBC))
import numpy as np
import torch
from torch.nn import functional as F
import entity_bc as E
import base_bc as B

ARMS = {
    'long': dict(turn_unit=False, positive_market=1.),
    'market': dict(turn_unit=False, positive_market=4.),
    'turn': dict(turn_unit=True, positive_market=1.),
}


def loss(ul, ml, yu, ym, ut, c):
    unit = F.cross_entropy(ul, yu, reduction='none')
    if c['turn_unit']:
        counts = torch.bincount(ut, minlength=len(ym))
        lu = (unit / counts[ut]).sum() / len(ym)
    else:
        lu = unit.mean()
    market = F.cross_entropy(ml.reshape(-1, E.F.NB), ym.reshape(-1), reduction='none').reshape_as(ym)
    weight = torch.where(ym > 0, c['positive_market'], 1.)
    lm = (market * weight).sum() / weight.sum()
    return lu + .5 * lm


@torch.no_grad()
def fidelity(net, d, games, tau, batch):
    """Decoded bucket metrics, per-turn worker accuracy, and phase breakdown."""
    net.eval()
    total = dict(turns=0, units=0, unit_correct=0, unit_exact=0, market_exact=0,
                 joint_exact=0, positive=0, positive_correct=0, tp=0, fp=0, fn=0, score_sum=0.)
    phases = {p: dict(turns=0, joint=0, market=0, units=0, correct=0) for p in ('opening', 'middle', 'late')}
    keys = {k: dict(actual=0, predicted=0, true_positive=0, exact_positive_bucket=0) for k in E.F.MKEYS}
    score_rows = torch.cat([torch.arange(r, r+n, device=d.dev) for r, n in games])
    # Original episode turn offset, not concatenated dataset offset.
    offsets = torch.zeros(len(d.M), dtype=torch.long, device=d.dev)
    for m in d.metadata:
        offsets[m['r0']:m['r0']+m['n']] = torch.arange(m['n'], device=d.dev)
    tau = torch.tensor(tau, device=d.dev)
    for i in range(0, len(score_rows), batch):
        rows, ut, ix, ul, ml, _ = E.run_batch(net, d, score_rows[i:i+batch], 1, False)
        yu, ym = d.UL[ix], d.M[rows]
        prob = ml.softmax(-1)
        pm = torch.where(1-prob[:,:,0] > tau, 1+prob[:,:,1:].argmax(-1), 0)
        right = ul.argmax(-1) == yu
        count = torch.bincount(ut, minlength=len(rows))
        wrong = torch.zeros(len(rows), device=d.dev).scatter_add_(0, ut, (~right).float())
        ux, mx = wrong == 0, (pm == ym).all(-1)
        nz = ym > 0
        # Fixed, equal weighting of turn unit error, positive bucket error, and inactivity error.
        pn = nz.sum(-1)
        nzerr = ((pm != ym) & nz).sum(-1) / pn.clamp_min(1)
        zerr = ((pm > 0) & ~nz).sum(-1) / (~nz).sum(-1).clamp_min(1)
        total['score_sum'] += float((wrong/count + nzerr + zerr).sum())
        total['turns'] += len(rows); total['units'] += len(ix)
        total['unit_correct'] += int(right.sum()); total['unit_exact'] += int(ux.sum())
        total['market_exact'] += int(mx.sum()); total['joint_exact'] += int((ux & mx).sum())
        total['positive'] += int(nz.sum()); total['positive_correct'] += int(((pm == ym) & nz).sum())
        total['tp'] += int(((pm > 0) & nz).sum()); total['fp'] += int(((pm > 0) & ~nz).sum())
        total['fn'] += int(((pm == 0) & nz).sum())
        off = offsets[rows]
        for k, key in enumerate(E.F.MKEYS):
            keys[key]['actual'] += int(nz[:,k].sum())
            keys[key]['predicted'] += int((pm[:,k]>0).sum())
            keys[key]['true_positive'] += int(((pm[:,k]>0)&nz[:,k]).sum())
            keys[key]['exact_positive_bucket'] += int(((pm[:,k]==ym[:,k])&nz[:,k]).sum())
        for p, mask in [('opening', off < 144), ('middle', (off >= 144) & (off < 480)), ('late', off >= 480)]:
            ph = phases[p]
            ph['turns'] += int(mask.sum()); ph['joint'] += int(((ux & mx) & mask).sum())
            ph['market'] += int((mx & mask).sum()); ph['units'] += int(mask[ut].sum())
            ph['correct'] += int((right & mask[ut]).sum())
    total['selection_score'] = total['score_sum'] / total['turns']
    for key, den in [('unit_accuracy', 'units'), ('whole_unit_turn_accuracy', 'turns'),
                     ('market_turn_accuracy', 'turns'), ('joint_turn_accuracy', 'turns'),
                     ('nonzero_bucket_accuracy', 'positive')]:
        num = {'unit_accuracy':'unit_correct', 'whole_unit_turn_accuracy':'unit_exact',
               'market_turn_accuracy':'market_exact', 'joint_turn_accuracy':'joint_exact',
               'nonzero_bucket_accuracy':'positive_correct'}[key]
        total[key] = total[num] / max(1, total[den])
    total['market_precision'] = total['tp']/max(1,total['tp']+total['fp'])
    total['market_recall'] = total['tp']/max(1,total['tp']+total['fn'])
    total['phase_counts'] = phases
    total['market_key_counts'] = keys
    return total


def load(team, dev, smoke=False):
    path = ROOT / 'submissions/submission_67' / ('data6_' + team)
    rows = [json.loads(x) for x in (path/'index.jsonl').read_text(encoding='utf-8').splitlines()]
    external = set(json.loads((HERE/'inputs/worlds.json').read_text())) if (HERE/'inputs/worlds.json').exists() else set()
    assert not {str(r['ep']) for r in rows} & external, 'External teacher-world leakage'
    assert len({(r['ep'], r['seat']) for r in rows}) == len(rows)
    d = E.Data(str(path), dev=dev, restyle={(r['ep'],r['seat']):0 for r in rows}, target_style=0, threads=16)
    parent_manifest = json.loads((HERE/'inputs/parent_manifest.json').read_text(encoding='utf-8'))
    parent_eps = {m['ep'] for m in parent_manifest['games']}
    # Hash-balanced by submission, with all parent-exposed episodes confined to fine-tune training.
    splits={m['ep']:'train' for m in d.metadata}
    for sub in {m['sub'] for m in d.metadata}:
        unseen=sorted({m['ep'] for m in d.metadata if m['sub']==sub and m['ep'] not in parent_eps},
                      key=lambda ep:hashlib.sha256(f'clone2h-split-v1-{ep}'.encode()).digest())
        n=max(1,round(len(unseen)*.15)) if unseen else 0
        for ep in unseen[:n]:splits[ep]='cal'
        for ep in unseen[n:2*n]:splits[ep]='val'
    for attr,label in [('train_games','train'),('cal_games','cal'),('val_games','val')]:
        setattr(d,attr,[(m['r0'],m['n']) for m in d.metadata if splits[m['ep']]==label])
    assert d.train_games and d.cal_games and d.val_games
    assert not {ep for ep,s in splits.items() if s!='train'} & parent_eps
    d.clone_splits=splits
    print('Parent-independent team split:', {s:sum(v==s for v in splits.values()) for s in ('train','cal','val')},flush=True)
    if smoke:
        d.train_games = [(d.train_games[0][0],32)]
        d.cal_games = [(d.cal_games[0][0],16)]
        d.val_games = [(d.val_games[0][0],16)]
    return d


def run_team(team, args, deadline):
    dev = args.device
    d = load(team, dev, args.smoke)
    parent = HERE/'inputs/worker_hybrid.pt'
    blob = torch.load(parent, map_location=dev, weights_only=False)
    records = {}
    for name, ablation in ARMS.items():
        arm = team+'_'+name
        out = args.out/arm
        out.mkdir(parents=True, exist_ok=True)
        cfg = dict(blob['cfg'], style=0, lr=args.lr, clone_ablation=ablation)
        manifest = dict(parent_sha256=E.digest(parent), cfg=cfg, epochs=args.epochs, batch=args.batch,
                        seed=0, data=[{k:m[k] for k in ('ep','seat','sub')} for m in d.metadata],
                        data_sha256=E.digest(HERE/'inputs/bundle_manifest.json'),
                        source_sha256=E.digest(__file__), smoke=args.smoke)
        manifest['splits']=d.clone_splits
        E.guard_manifest(out/'manifest.json', json.loads(json.dumps(manifest)))
        net = E.Model(cfg,d.NG).to(dev)
        net.load_state_dict(blob['net'])
        opt = torch.optim.AdamW(net.parameters(),lr=args.lr,weight_decay=1e-4)
        steps = math.ceil(sum(n for _,n in d.train_games)/args.batch)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt,steps*args.epochs,eta_min=args.lr*.05)
        scaler = torch.amp.GradScaler('cuda',enabled=dev.startswith('cuda') and E.amp_dtype(dev)==torch.float16)
        history=[]; start=0; best=float('inf'); stale=0
        if (out/'resume.pt').exists():
            ck=torch.load(out/'resume.pt',map_location=dev,weights_only=False)
            net.load_state_dict(ck['net']);opt.load_state_dict(ck['opt']);sched.load_state_dict(ck['sched'])
            scaler.load_state_dict(ck['scaler']);history=ck['history'];start=ck['epoch']+1
            best=ck['best'];stale=ck['stale']
        else:
            _,p,t=E.evaluate(net,d,cfg,args.batch,calibration=True)
            tau=B.calibrate(p,t)
            ev=fidelity(net,d,d.val_games,tau,args.batch)
            history=[dict(epoch=-1,**ev)]
            best=ev['selection_score']
            E.atomic_torch(out/'best.pt',dict(cfg=cfg,ng=d.NG,tau=tau,net=net.state_dict(),epoch=-1))
            E.atomic_json(out/'parent_metrics.json',ev)
        records[arm]=dict(net=net,opt=opt,sched=sched,scaler=scaler,history=history,start=start,
                          best=best,stale=stale,out=out,cfg=cfg,steps=steps)
    # Epoch round-robin gives each ablation equal access to the wall-clock budget.
    for epoch in range(args.epochs):
        for arm,r in records.items():
            if epoch<r['start'] or r['stale']>=args.patience:
                continue
            if time.monotonic()>=deadline:
                break
            torch.manual_seed(1000+epoch)
            order=torch.from_numpy(B.epoch_starts(d.train_games,1,np.random.default_rng(1000+epoch))).to(dev)
            net=r['net'];net.train();t0=time.monotonic();loss_sum=0.;finished=True
            for i in range(r['steps']):
                if time.monotonic()>=deadline:
                    finished=False;break
                rows,ut,ix,ul,ml,_=E.run_batch(net,d,order[i*args.batch:(i+1)*args.batch],1,True)
                value=loss(ul,ml,d.UL[ix],d.M[rows],ut,r['cfg']['clone_ablation'])
                r['opt'].zero_grad(set_to_none=True);r['scaler'].scale(value).backward()
                r['scaler'].unscale_(r['opt']);torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
                scale=r['scaler'].get_scale();r['scaler'].step(r['opt']);r['scaler'].update()
                if r['scaler'].get_scale()>=scale:r['sched'].step()
                loss_sum+=value.item()
                if (i+1)%50==0:
                    rate=(i+1)*args.batch/(time.monotonic()-t0)
                    print(arm,'epoch',epoch+1,'step',i+1,'/',r['steps'],f'{rate:.0f} turns/s',flush=True)
            if not finished:
                # Retain last complete epoch. No partial epoch is promoted or silently resumed.
                print(arm,'deadline: discarded partial epoch',flush=True);break
            _,p,t=E.evaluate(net,d,r['cfg'],args.batch,calibration=True)
            tau=B.calibrate(p,t)
            ev=fidelity(net,d,d.val_games,tau,args.batch)
            row=dict(epoch=epoch,loss=loss_sum/r['steps'],seconds=time.monotonic()-t0,**ev)
            r['history'].append(row)
            if ev['selection_score']<r['best']:
                r['best']=ev['selection_score'];r['stale']=0
                E.atomic_torch(r['out']/'best.pt',dict(cfg=r['cfg'],ng=d.NG,tau=tau,net=net.state_dict(),epoch=epoch))
            else:r['stale']+=1
            E.atomic_torch(r['out']/'resume.pt',dict(net=net.state_dict(),opt=r['opt'].state_dict(),
                           sched=r['sched'].state_dict(),scaler=r['scaler'].state_dict(),history=r['history'],
                           epoch=epoch,best=r['best'],stale=r['stale']))
            E.atomic_json(r['out']/'metrics.json',dict(history=r['history'],best_score=r['best'],
                          status='experimental_not_promoted'))
            print(arm,json.dumps(row),flush=True)
        if time.monotonic()>=deadline:break
    finalists=[]
    for arm,r in records.items():
        if not (r['out']/'best.pt').exists():continue
        best=torch.load(r['out']/'best.pt',map_location=dev,weights_only=False)
        r['net'].load_state_dict(best['net'])
        pkg=args.out/'packages'/arm/'main.py'
        E.export(r['out']/'best.pt',pkg,half=False)
        # Raise inference errors during research so PASS fallbacks cannot hide failures.
        text=pkg.read_text(encoding='utf-8')
        wrapper="def agent(obs, config=None):\n    try:\n        return act(obs)\n    except Exception:\n        return {'farmer': ['PASS'], 'hands': [], 'market': []}"
        assert wrapper in text
        pkg.write_text(text.replace(wrapper,'def agent(obs, config=None):\n    return act(obs)'),encoding='utf-8')
        parity=E.parity(r['out']/'best.pt',d,count=2 if args.smoke else 32)
        E.atomic_json(r['out']/'parity.json',parity)
        finalists.append(dict(arm=arm,score=r['best'],epoch=best['epoch'],package=str(pkg),sha256=E.digest(pkg)))
    if finalists:
        winner=min(finalists,key=lambda v:v['score'])
        E.atomic_json(args.out/(team+'_selection.json'),dict(winner=winner,arms=finalists,
                     criterion='internal validation decoded bucket and per-turn errors only',
                     external_teacher_worlds_used=False,status='experimental_not_promoted'))
    del records,d,blob
    gc.collect()
    if dev.startswith('cuda'):torch.cuda.empty_cache()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'runs')
    ap.add_argument('--teams',default='mmL')
    ap.add_argument('--epochs',type=int,default=18)
    ap.add_argument('--batch',type=int,default=512)
    ap.add_argument('--lr',type=float,default=1.25e-4)
    ap.add_argument('--patience',type=int,default=4)
    ap.add_argument('--minutes',type=float,default=65)
    ap.add_argument('--device',default='cuda')
    ap.add_argument('--smoke',action='store_true')
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    start=time.monotonic();teams=a.teams.split(',')
    # MMPQ gets priority; unused MMPQ time is available to Victor.
    for i,team in enumerate(teams):
        assert team in ('mmL','vicT')
        deadline=start+a.minutes*60*(.75 if len(teams)>1 and i==0 else 1.)
        if time.monotonic()<deadline:run_team(team,a,deadline)


if __name__=='__main__':main()
