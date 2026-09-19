"""Resumable official-interpreter evaluation, with full replay fidelity checks."""
import argparse
import copy
import importlib.util
import json
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__


def engine():
    path = Path(importlib.util.find_spec('kaggle_environments').origin).parent/'envs/kaggriculture/kaggriculture.py'
    ns = {'__file__':str(path), 'resolve_episode_seed':lambda env:env.info['seed']}
    exec(compile(path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed',''),str(path),'exec'),ns)
    return ns


def load(name, alias):
    path = ROOT/'submissions'/name/'main.py'
    if name.startswith('_'): path=ROOT/'kaggle_logs'/name/'main.py'
    spec=importlib.util.spec_from_file_location(alias,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def play(job):
    begun=time.perf_counter()
    g=engine()
    replay=json.loads(Path(job['replay']).read_text()) if 'replay' in job else None
    cfg=Attr(replay['configuration'] if replay else {'episodeSteps':720})
    seed=replay['info']['seed'] if replay else job['seed']
    env=Attr(configuration=cfg, info={'seed':seed}, done=False)
    state=[Attr(observation=Attr(step=0,farms=None),status='ACTIVE',action={},reward=0) for _ in range(2)]
    g['_initialize'](state,env)
    seat=replay['info']['TeamNames'].index('abozten') if replay else job['seat']
    mods=[None,None]
    mods[seat]=load(job['candidate'],'candidate')
    if not replay:mods[1-seat]=load(job['opponent'],'opponent')
    mismatch=[]
    peak=0
    route_snapshot={}
    for t in range(cfg['episodeSteps']-1):
        for s in (0,1):
            state[s].observation.step=t
            if mods[s]:
                stamp=time.perf_counter()
                state[s].action=mods[s].agent(copy.deepcopy(state[s].observation),cfg)
                peak=max(peak,time.perf_counter()-stamp)
            else:state[s].action=copy.deepcopy(replay['steps'][t+1][s]['action'])
        g['interpreter'](state,env)
        if t==144:
            route_snapshot={'shops':copy.deepcopy(state[0].observation.town['unlocked_shops']),
                            'route':getattr(mods[seat],'_IMPL',Attr(chassis=Attr(players={}))).chassis.players.get(seat,{}).get('route')}
        if replay and job['candidate']=='submission_29':
            expected=replay['steps'][t+1][0]['observation']
            for key in ('farms','market','town'):
                if state[0].observation[key]!=expected[key]:
                    mismatch.append([t,key]);break
    money=[f['money'] for f in state[0].observation.farms]
    errors={}
    for s,m in enumerate(mods):
        if m:
            for name,obj in vars(m).items():
                if isinstance(obj,dict) and ('REPORT' in name or 'STATS' in name):
                    for k,v in obj.items():
                        if 'error' in k and isinstance(v,(int,float)) and v:errors[f'{s}:{name}.{k}']=v
    return dict(job,seed=seed,money=money,margin=money[seat]-money[1-seat],
                fidelity_mismatches=mismatch[:5],errors=errors,seconds=round(time.perf_counter()-begun,2),
                peak_ms=round(peak*1000,2),telemetry=getattr(mods[seat],'_SUB30_REPORT',{}),route_snapshot=route_snapshot)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidates',required=True)
    p.add_argument('--replays',nargs='*')
    p.add_argument('--opponents',default='submission_29,submission_27,submission_24')
    p.add_argument('--seeds',default='42,100003,107922,41000000,41000145')
    p.add_argument('--out',required=True)
    p.add_argument('--workers',type=int,default=6)
    a=p.parse_args()
    jobs=[]
    for c in a.candidates.split(','):
        if a.replays:
            for folder in a.replays:
                for path in sorted(Path(folder).glob('*.json')):
                    jobs.append(dict(candidate=c,replay=str(path)))
        else:
            for o in a.opponents.split(','):
                for seed in map(int,a.seeds.split(',')):
                    for seat in (0,1):jobs.append(dict(candidate=c,opponent=o,seed=seed,seat=seat))
    out=Path(a.out);out.parent.mkdir(exist_ok=True,parents=True)
    key=lambda r:json.dumps({k:r[k] for k in ('candidate','replay','opponent','seed','seat') if k in r and (k!='seed' or 'replay' not in r)},sort_keys=True)
    done={key(json.loads(line)) for line in out.read_text().splitlines() if line.strip()} if out.exists() else set()
    jobs=[j for j in jobs if key(j) not in done]
    with ProcessPoolExecutor(max_workers=a.workers) as pool, out.open('a',buffering=1) as f:
        futures={pool.submit(play,j):j for j in jobs}
        for n,future in enumerate(as_completed(futures),1):
            row=future.result()
            f.write(json.dumps(row)+'\n')
            print(n,'/',len(jobs),row['candidate'],Path(row.get('replay',row.get('opponent',''))).stem,
                  row['seed'],row['margin'],'errors',row['errors'],'fidelity',len(row['fidelity_mismatches']),flush=True)


if __name__=='__main__':main()
