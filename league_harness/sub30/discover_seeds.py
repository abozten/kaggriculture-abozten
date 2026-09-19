"""Find shop-pair stress seeds cheaply with a fixed opening; verify in live tests."""
import copy
import json
import argparse
from pathlib import Path
from evaluate import Attr, engine, HERE

g=engine()
p=argparse.ArgumentParser();p.add_argument('--start',type=int,default=730000);p.add_argument('--count',type=int,default=12);args=p.parse_args()
rep=json.loads((HERE.parent/'sub29/replays/episode-110877335-replay.json').read_text())
found=[]
for seed in range(args.start,args.start+3000):
    env=Attr(configuration=Attr(rep['configuration']),info={'seed':seed},done=False)
    state=[Attr(observation=Attr(step=0),status='ACTIVE',action={},reward=0) for _ in range(2)]
    g['_initialize'](state,env)
    for t in range(144):
        for s in (0,1):
            state[s].observation.step=t
            state[s].action=rep['steps'][t+1][1]['action']
        g['interpreter'](state,env)
    if state[0].observation.town['unlocked_shops']==['YARN_STORE','SMOOTHIE_SHOP']:
        found.append(seed);print('found',seed,flush=True)
    if len(found)>=args.count:break
(HERE/f'route_seeds_{args.start}.json').write_text(json.dumps(found))
