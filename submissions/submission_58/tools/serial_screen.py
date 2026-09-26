import json,os,sys,time
sys.path.insert(0,'submissions/submission_58/tools')
import rg
rg.init(1)
J=json.load(open('submissions/submission_58/runs/wash_guard_jobs.json'))
J=[j for j in J if j[2] in (9822001,9926730) and ('herd_safe' not in j)]
out='submissions/submission_58/runs/wash_guard_screen.jsonl'
done=set()
if os.path.exists(out):
 for l in open(out):
  r=json.loads(l)
  if 'm' in r:done.add((r['a'],r['b'],r['seed']))
print('jobs',len(J),'todo',len(J)-len(done),flush=True)
for k,j in enumerate(J):
 if tuple(j) in done:continue
 t=time.time();r=rg.play(j);r['crn']=1
 with open(out,'a',encoding='utf-8') as f:f.write(json.dumps(r)+'\n')
 print(k+1,len(J),j,r.get('m',r.get('error','')[-120:]),round(time.time()-t,1),flush=True)
