"""Closed-loop local screen for frozen worker-ViT and its two fine-tuned heads."""
import contextlib
import argparse
import io
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import run as R  # noqa: E402
sys.path.insert(0,str(R.SRC))
import evaluate as E  # noqa: E402

OPPS={'vit2':R.HERE.parent.parent/'submissions'/'submission_67'/'build'/'temporal_screen_vit2'/'main.py',
      'v4df':R.HERE.parent/'sub67_seqbc'/'kagg_s67'/'opponents'/'v4df_main.py'}
SEEDS=E.seed_list('temporal-dev',3)


class Runtime:
    def __init__(self,name,parent):
        self.name=name
        self.spatial=R.X.Model(parent['cfg'],parent['ng']).cuda().eval()
        self.spatial.load_state_dict(parent['net'])
        self.head=R.Heads(parent['net'],False).cuda().eval()
        if name!='parent':
            blob=torch.load(R.OUT/(name+'.pt'),map_location='cpu',weights_only=False)
            assert blob['parent_sha256']==R.sha(R.PARENT)
            self.head=R.Heads(parent['net'],blob['temporal']).cuda().eval()
            self.head.load_state_dict(blob['state'])
        self.reset()

    def reset(self):
        self.hist=[];self.last_step=-1;self.last_player=None

    def step(self,obs):
        step=int(obs.get('step',0) or 0)
        player=int(obs['player'])
        if step<=self.last_step or player!=self.last_player:
            self.reset()
        self.last_step=step;self.last_player=player

    @torch.inference_mode()
    def forward(self,grid,glob,units):
        g=torch.from_numpy(grid)[None].cuda()
        gl=torch.from_numpy(glob)[None].cuda()
        u=torch.from_numpy(units).cuda()
        ut=torch.zeros(len(u),dtype=torch.long,device='cuda')
        if self.head is None:
            ul,ml,_=self.spatial(g,gl,None,None,1,1,ut,u,None)
        else:
            at,pooled,hmax,gp=self.spatial.trunk(g,gl,ut,u)
            cur=torch.cat([pooled,hmax,gp],1)[0].half()
            self.hist.append(cur)
            self.hist=self.hist[-R.WINDOW:]
            S=torch.zeros((R.WINDOW,576),dtype=torch.float16,device='cuda')
            S[-len(self.hist):]=torch.stack(self.hist)
            counts=torch.zeros(R.WINDOW,dtype=torch.short,device='cuda');counts[-1]=len(u)
            game0=torch.zeros(R.WINDOW,dtype=torch.long,device='cuda');game0[-1]=R.WINDOW-len(self.hist)
            data=dict(S=S,A=at.half(),U=u,UL=torch.zeros(len(u),dtype=torch.short,device='cuda'),
                      M=torch.zeros((R.WINDOW,R.X.F.NM),dtype=torch.int8,device='cuda'),
                      counts=counts,start=torch.zeros(R.WINDOW,dtype=torch.long,device='cuda'),game0=game0)
            with torch.autocast('cuda',dtype=torch.bfloat16):
                ul,ml,_,_=self.head(torch.tensor([R.WINDOW-1],device='cuda'),data)
        return ul.float().cpu().numpy(),ml[0].float().cpu().numpy()


def policy(name,parent):
    # Reuse the unchanged legal-action mask, market decoder and feature encoder.
    code=(R.SRC/'src'/'agent.py').read_text(encoding='utf-8')
    code=code.replace('STYLE = 14\n',f"STYLE = {parent['cfg']['style']}\n")
    code=code.replace('TAU = None ', 'TAU = %r ' % parent['tau'])
    space={'__name__':f'temporal_{name}','WEIGHTS':{}}
    exec(compile(code,'agent.py','exec'),space)
    runtime=Runtime(name,parent)
    space['NpNet']=lambda _:runtime
    def act(obs,config=None):
        runtime.step(obs)
        return space['act'](obs)
    return act


def play(name,opp,seed,seat,parent):
    from kaggle_environments import make
    from threadpoolctl import threadpool_limits
    row=dict(arm=name,opp=opp,seed=seed,seat=seat)
    try:
        with threadpool_limits(1),contextlib.redirect_stdout(io.StringIO()):
            mine=policy(name,parent)
            other=E.load_agent(OPPS[opp])
            calls=[0,0];errors=[0,0];dur=[];messages=[]
            def wrap(fn,i):
                def call(obs,cfg):
                    calls[i]+=1;t0=time.perf_counter()
                    try:return fn(obs,cfg)
                    except Exception as e:
                        errors[i]+=1
                        if len(messages)<3:messages.append(repr(e))
                        return {'farmer':['PASS'],'hands':[],'market':[]}
                    finally:
                        if i==0:dur.append(time.perf_counter()-t0)
                return call
            a,b=wrap(mine,0),wrap(other,1)
            env=make('kaggriculture',configuration={'episodeSteps':720,'seed':seed,'actTimeout':1,'runTimeout':1000000},debug=False)
            env.run([a,b] if seat==0 else [b,a])
            last=env.steps[-1]
            rewards=[float(x.reward or 0) for x in last]
            status=[x.status for x in last]
            turns=len(env.steps)-1
            row.update(me=rewards[seat],them=rewards[1-seat],status=status,turns=turns,calls=calls,
                       errors=errors,exception_messages=messages,ms_mean=float(np.mean(dur)*1000),ms_max=float(max(dur)*1000))
            row['valid']=not any(errors) and status==['DONE','DONE'] and turns==719 and calls==[turns,turns]
    except Exception as e:
        row.update(valid=False,error=repr(e))
    return row


def summarize(rows):
    groups={}
    for r in rows:
        if r.get('valid'):
            groups.setdefault(r['arm'],[]).append(r)
    keys={(r['opp'],r['seed'],r['seat']) for r in groups.get('parent',[])}
    report={'games':{k:len(v) for k,v in groups.items()},'paired':{}}
    for arm in ('stateless','temporal'):
        amap={(r['opp'],r['seed'],r['seat']):r for r in groups.get(arm,[])}
        bmap={(r['opp'],r['seed'],r['seat']):r for r in groups.get('parent',[])}
        common=keys & set(amap)
        diffs=[(amap[k]['me']-amap[k]['them'])-(bmap[k]['me']-bmap[k]['them']) for k in sorted(common)]
        report['paired'][arm]=dict(games=len(diffs),mean_margin_delta=float(np.mean(diffs)) if diffs else None,
                                   wins=sum(d>0 for d in diffs),losses=sum(d<0 for d in diffs),
                                   mean_ms=float(np.mean([r['ms_mean'] for r in groups.get(arm,[])])) if groups.get(arm) else None)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--max-games',type=int,default=12)
    args=parser.parse_args()
    parent=torch.load(R.PARENT,map_location='cpu',weights_only=False)
    path=R.OUT/'games_vit2_v4df.jsonl'
    signature=dict(parent_sha256=R.sha(R.PARENT),head_sha256={n:R.sha(R.OUT/(n+'.pt')) for n in ('stateless','temporal')},
                   opponents={n:R.sha(p) for n,p in OPPS.items()},seeds=SEEDS)
    R.X.guard_manifest(R.OUT/'games_vit2_v4df.manifest.json',signature)
    rows=[json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    done={(r['arm'],r['opp'],r['seed'],r['seat']) for r in rows if r.get('valid')}
    jobs=[(a,o,s,seat) for s in SEEDS for o in OPPS for a in ('parent','stateless','temporal') for seat in (0,1) if (a,o,s,seat) not in done]
    jobs=jobs[:args.max_games]
    print(len(jobs),'remaining games',flush=True)
    with path.open('a',buffering=1) as f:
        for i,(a,o,s,seat) in enumerate(jobs,1):
            t0=time.time();row=play(a,o,s,seat,parent)
            f.write(json.dumps(row)+'\n');rows.append(row)
            print(i,'/',len(jobs),a,o,s,seat,'valid',row.get('valid'),'margin',row.get('me',0)-row.get('them',0),'seconds',round(time.time()-t0,1),flush=True)
    report=summarize(rows)
    R.X.atomic_json(R.OUT/'games_vit2_v4df_report.json',report)
    print(json.dumps(report),flush=True)
