"""Batched pinned and live audits, using compact precomputed teacher worlds."""
import argparse
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'submissions/submission_67/tools'),str(ROOT),str(HERE)]
os.environ.setdefault('S67_SRC',str(ROOT/'experiments/sub67_entitybc/src'))
os.environ.setdefault('S67_NSTYLE','32')
os.environ.setdefault('S67_OPP_DETAIL','0')
import bgauntlet as BG
import bpin as BP


def world(path):
    ep=str(Path(path).stem)
    if not hasattr(world,'cache'):
        world.cache=json.loads((HERE/'inputs/worlds.json').read_text())
        for w in world.cache.values():w['spawns']={int(k):v for k,v in w['spawns'].items()}
    return world.cache[ep]


def init():
    registry=json.loads(Path(os.environ['CLONE_REGISTRY']).read_text())
    BG.GF.gauntlet.AGENTS.update(registry)
    if os.environ.get('CLONE_PINNED')=='1':
        BP.world=world
        BP.init()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['pinned','live'])
    ap.add_argument('run',type=Path)
    ap.add_argument('--procs',type=int,default=6)
    ap.add_argument('--threads',type=int,default=8)
    ap.add_argument('--seeds',type=int,default=24)
    ap.add_argument('--limit-worlds',type=int,default=0)
    ap.add_argument('--serial',action='store_true',help='NumPy verification without process spawning')
    a=ap.parse_args();a.run=a.run.resolve()
    selection=json.loads((a.run/'mmL_selection.json').read_text())
    winner=selection['winner']['arm'];candidate='s67_c2h_'+winner
    registry={candidate:selection['winner']['package']}
    for name in ('mmL','vicT','whyb_R4','dsmT_R4a'):
        registry['s67_'+name]=str((HERE/'inputs/baselines'/name/'main.py').resolve())
    for team in ('vicT',):
        if (a.run/(team+'_selection.json')).exists():
            w=json.loads((a.run/(team+'_selection.json')).read_text())['winner']
            registry['s67_c2h_'+w['arm']]=w['package']
    path=a.run/'registry.json';path.write_text(json.dumps(registry,indent=2))
    os.environ['CLONE_REGISTRY']=str(path)
    os.environ['CLONE_PINNED']=str(int(a.mode=='pinned'))
    if a.mode=='pinned':
        eps=sorted(map(int,json.loads((HERE/'inputs/worlds.json').read_text())))
        if a.limit_worlds:eps=eps[:a.limit_worlds]
        candidates=[candidate,'s67_mmL','s67_whyb_R4']
        jobs=[(c,str(e)+'.json',e) for e in eps for c in candidates]
    else:
        # All policies face the same callable opponents, seed, and seat; R4 mirror is the paired baseline.
        from evaluate import seed_list
        seeds=seed_list('clone2h-live-20260930',a.seeds)
        candidates=[candidate,'s67_mmL','s67_whyb_R4']
        if any(n.startswith('s67_c2h_vicT') for n in registry):
            candidates += [n for n in registry if n.startswith('s67_c2h_vicT')]+['s67_vicT']
        opponents=['s67_whyb_R4','s67_dsmT_R4a']
        jobs=[(c,o,s) for s in seeds for c in candidates for o in opponents]
        jobs += [(o,c,s) for s in seeds for c in candidates for o in opponents]
    jobs=list(dict.fromkeys(jobs))
    out=a.run/(a.mode+'.jsonl')
    manifest=dict(jobs=[list(j) for j in jobs],registry={k:__import__('hashlib').sha256(Path(v).read_bytes()).hexdigest()
                                    for k,v in registry.items()},
                  mode=a.mode,backend='numpy_serial' if a.serial else 'torch_batched',
                  engine=__import__('importlib.metadata',fromlist=['version']).version('kaggle-environments'),
                  evaluators={str(Path(p).name):__import__('hashlib').sha256(Path(p).read_bytes()).hexdigest()
                              for p in (__file__,BG.__file__,BP.__file__,BG.GF.__file__)},
                  worlds_sha256=__import__('hashlib').sha256((HERE/'inputs/worlds.json').read_bytes()).hexdigest())
    from entity_bc import guard_manifest
    guard_manifest(out.with_suffix('.manifest.json'),manifest)
    done=set()
    if out.exists():
        for line in out.read_text().splitlines():
            r=json.loads(line)
            if 'error' not in r:done.add((r['a'],r['b'] if a.mode=='live' else str(r['seed'])+'.json',r['seed']))
    jobs=[j for j in jobs if j not in done]
    print(a.mode,len(jobs),'remaining games',flush=True)
    if jobs and a.serial:
        os.environ['BG_NUMPY']='1'
        init()
        with out.open('a',encoding='utf-8',buffering=1) as fo:
            for job in jobs:
                result=BG._play(job,None)
                fo.write(json.dumps(result)+'\n')
                print(result['a'],result['seed'],result.get('m',result.get('error')),flush=True)
    elif jobs:BG.run_jobs(jobs,str(out),a.procs,a.threads,init='clone_bench:init')


if __name__=='__main__':
    sys.path.insert(0,str(ROOT/'experiments/sub67_entitybc'))
    main()
