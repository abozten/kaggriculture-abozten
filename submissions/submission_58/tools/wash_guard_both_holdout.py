import sys,json,os,time
sys.path.insert(0,'submissions/submission_58/tools');import rg
rg.init(1)
seeds=(12033001,12137730)
opps=('cha22','v57','pop_robust','herd_safe')
J=[[a,b,s] for c in ('xtb_ridge4','wash_guard_both') for o in opps for s in seeds for a,b in ((c,o),(o,c))]
out='submissions/submission_58/runs/wash_guard_both_holdout.jsonl';done=set()
if os.path.exists(out):
 for l in open(out):
  r=json.loads(l)
  if 'm' in r:done.add((r['a'],r['b'],r['seed']))
print('jobs',len(J),'todo',len(J)-len(done),flush=True)
for i,j in enumerate(J,1):
 if tuple(j) in done:continue
 t=time.time();r=rg.play(j);r['crn']=1
 with open(out,'a',encoding='utf-8') as f:f.write(json.dumps(r)+'\n')
 print(i,len(J),j,r.get('m',r.get('error','')[-120:]),round(time.time()-t,1),flush=True)
