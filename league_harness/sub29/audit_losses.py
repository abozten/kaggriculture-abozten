"""Reconstruct each recorded turn's unit actions and exact market cash flows."""
import json
from pathlib import Path
from collections import Counter
from types import SimpleNamespace as NS
import importlib.util

HERE = Path(__file__).resolve().parent
engine = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
g = {'__file__': str(engine)}
exec(engine.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', ''), g)
commit = g['_commit_unit']
rows = []
for path in sorted((HERE / 'replays').glob('*.json')):
    rep = json.loads(path.read_text())
    st = rep['steps']
    us = rep['info']['TeamNames'].index('abozten')
    flow, quantities, harvest = [Counter(), Counter()], [Counter(), Counter()], [Counter(), Counter()]
    mismatch = []
    events = []
    for t in range(len(st)-1):
        obs = json.loads(json.dumps(st[t][0]['observation']))
        farms = obs['farms']
        priv = [json.loads(json.dumps(st[t][s]['observation']['private'])) for s in (0,1)]
        actions = [st[t+1][s].get('action') or {} for s in (0,1)]
        per = [Counter(), Counter()]
        def record(op, item, price, farm, private, market, shed_capacity=100):
            s = 0 if farm is farms[0] else 1
            ok = commit(op, item, price, farm, private, market, shed_capacity)
            if ok:
                key = op + ':' + item
                flow[s][key] += price
                quantities[s][key] += 1
                per[s][key] += price
            return ok
        g['_commit_unit'] = record
        for s in (0,1):
            cmds = [actions[s].get('farmer', ['PASS']), *actions[s].get('hands', [])]
            demand = Counter(c[1] for c in cmds if len(c)>1 and c[0]=='PLANT')
            blocked = {c for c,n in demand.items() if n>priv[s]['seeds'].get(c,0)}
            for a,c in enumerate(cmds):
                if len(c)>1 and c[0]=='PLANT' and c[1] in blocked: c=['PASS']
                old = Counter(priv[s]['inventories'][a]) if a<len(priv[s]['inventories']) else Counter()
                g['_apply_unit_action'](farms[s],priv[s],a,c,10,t//24,24,100)
                if c[0]=='HARVEST' and a<len(priv[s]['inventories']):
                    harvest[s].update(Counter(priv[s]['inventories'][a])-old)
        state = [NS(observation=NS(farms=farms, market=obs['market'], private=priv[s]), action=actions[s]) for s in (0,1)]
        g['_process_market'](state, NS(configuration=rep['configuration']))
        actual = st[t+1][0]['observation']['farms']
        if any(farms[s]['money'] != actual[s]['money'] for s in (0,1)):
            mismatch.append(t)
        if any(per): events.append({'step':t, 'cash':[dict(x) for x in per]})
    gaps = {t:st[t][0]['observation']['farms'][us]['money']-st[t][0]['observation']['farms'][1-us]['money'] for t in (24,48,144,240,360,480,600,719)}
    row = dict(episode=rep['info']['EpisodeId'], opponent=rep['info']['TeamNames'][1-us], us=us,
               status=rep['statuses'], gaps=gaps, flow=[dict(x) for x in flow], quantities=[dict(x) for x in quantities],
               harvest=[dict(x) for x in harvest], mismatches=mismatch, events=events,
               shops=st[145][0]['observation']['town']['unlocked_shops'])
    rows.append(row)
    diffs = {k:flow[us][k]-flow[1-us][k] for k in set(flow[0])|set(flow[1])}
    print(row['episode'], row['opponent'], gaps, 'mismatch',len(mismatch), 'shops',row['shops'], flush=True)
    print(' cash differences',sorted(diffs.items(), key=lambda x:x[1]),flush=True)
    print(' harvest', [dict(harvest[s]) for s in (us,1-us)], flush=True)
(HERE/'loss_audit.json').write_text(json.dumps(rows,indent=2))
