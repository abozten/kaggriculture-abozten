import contextlib, importlib.util, io, json, os, pathlib, sys, time
from kaggle_environments import make
ROOT=pathlib.Path.cwd()
paths={
 'sub39':ROOT/'submissions/submission_39/main.py',
 'sub40':ROOT/'submissions/submission_40/dist/main.py',
 'ahmetberat':ROOT/'other_people/ahmetberat/main.py',
 'farming_score_v2':ROOT/'other_people/farming_score_v2/main.py',
 'pipe16':ROOT/'other_people/pipe16/main.py',
 'v47':ROOT/'other_people/v47/main.py',
 'v50':ROOT/'other_people/v50/main.py',
 'v54':ROOT/'other_people/v54/main.py',
 'sub42':ROOT/'submissions/submission_42/dist/main.py',
}
def load(name,path):
 spec=importlib.util.spec_from_file_location('agent_'+name, str(path)); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m.agent
agents={n:load(n,p) for n,p in paths.items()}
results=[]; seeds=[700,900,5000]
for opp_name in [n for n in agents if n!='sub42']:
 for seed in seeds:
  for seat in (0,1):
   pair=[None,None]; pair[seat]=agents['sub42']; pair[1-seat]=agents[opp_name]
   t=time.time()
   with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
    env=make('kaggriculture',configuration={'episodeSteps':720,'seed':seed},debug=False)
    env.run(pair)
   last=env.steps[-1]
   money=[last[i]['observation']['farms'][i]['money'] for i in (0,1)]
   margin=money[seat]-money[1-seat]
   row={'opp':opp_name,'seed':seed,'seat':seat,'margin':margin,'ours':money[seat],'opp_money':money[1-seat],'seconds':round(time.time()-t,1)}
   results.append(row)
   print(json.dumps(row),flush=True)
path=ROOT/'submissions/submission_42/analysis/seed_archetype_eval.json'
path.write_text(json.dumps({'seeds':seeds,'results':results},indent=2))
print('SAVED',path)
for opp_name in [n for n in agents if n!='sub42']:
 rows=[r for r in results if r['opp']==opp_name]
 wins=sum(r['margin']>0 for r in rows); losses=sum(r['margin']<0 for r in rows)
 print('SUMMARY',opp_name,'W-L-T',wins,losses,len(rows)-wins-losses,'mean_margin',round(sum(r['margin'] for r in rows)/len(rows)))
