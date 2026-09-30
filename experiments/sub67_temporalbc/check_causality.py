"""Behavioral checks of the trained temporal head's history boundaries."""
import json
from pathlib import Path

import torch
import run as R


def logits(net,data,row):
    with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):
        a,m,_,_=net(torch.tensor([row],device='cuda'),data)
    return a.float(),m.float()


if __name__=='__main__':
    cache=torch.load(R.OUT/'features.pt',map_location='cpu',weights_only=True)
    data=R.to_gpu(cache)
    parent=torch.load(R.PARENT,map_location='cpu',weights_only=False)
    blob=torch.load(R.OUT/'temporal.pt',map_location='cpu',weights_only=False)
    net=R.Heads(parent['net'],True).cuda().eval();net.load_state_dict(blob['state'])
    r0,n=cache['val_games'][0]
    r=r0+128
    a0,m0=logits(net,data,r)
    backup=data['S'][r+1].clone();data['S'][r+1].fill_(100)
    af,mf=logits(net,data,r);data['S'][r+1]=backup
    assert torch.equal(a0,af) and torch.equal(m0,mf),'future information leaked'
    backup=data['S'][r-1].clone();data['S'][r-1].fill_(100)
    ap,mp=logits(net,data,r);data['S'][r-1]=backup
    past_delta=max((a0-ap).abs().max().item(),(m0-mp).abs().max().item())
    assert past_delta>0,'trained temporal head ignores history'
    a0,m0=logits(net,data,r0)
    backup=data['S'][r0-1].clone();data['S'][r0-1].fill_(100)
    ax,mx=logits(net,data,r0);data['S'][r0-1]=backup
    assert torch.equal(a0,ax) and torch.equal(m0,mx),'history crossed game boundary'
    report=dict(future_change=0.,previous_turn_change=past_delta,prior_game_change=0.,status='pass')
    R.X.atomic_json(R.OUT/'causality.json',report)
    print(json.dumps(report),flush=True)
