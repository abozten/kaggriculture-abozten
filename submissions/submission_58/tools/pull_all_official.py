import os,sys,subprocess,concurrent.futures,json,pathlib
sys.stdout.reconfigure(encoding='utf-8')
root=pathlib.Path('submissions/submission_58/runs/official_replays').resolve();root.mkdir(parents=True,exist_ok=True)
repo=pathlib.Path('.').resolve()
assert root.is_relative_to(repo)
env=os.environ.copy()
for k in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy'):env[k]=''
p=subprocess.run(['kaggle','competitions','episodes','56560762','-v'],capture_output=True,text=True,env=env,check=True)
ids=[int(s.split(',')[0]) for s in p.stdout.splitlines() if s.startswith('113')]
existing={r['ep']:r for r in json.load(open('submissions/submission_58/runs/official_index.json',encoding='utf-8'))}
def get(ep):
 if ep in existing:return existing[ep]
 f=root/f'episode-{ep}-replay.json'
 if not f.exists():
  p=subprocess.run(['kaggle','competitions','replay',str(ep),'-p',str(root)],capture_output=True,text=True,env=env)
  if p.returncode:return dict(ep=ep,error=p.stderr[-300:])
 try:
  d=json.load(open(f,encoding='utf-8'));s=d['info']['TeamNames'].index('abozten');o=1-s
  r=dict(ep=ep,seed=d['info']['seed'],seat=s,opponent=d['info']['TeamNames'][o],margin=d['rewards'][s]-d['rewards'][o],money=d['rewards'][s],opponent_money=d['rewards'][o],shops=d['steps'][-1][0]['observation']['town']['unlocked_shops'],status=d['statuses'])
  if r['margin']>=0 and f.is_relative_to(root):f.unlink()
  return r
 except Exception as e:return dict(ep=ep,error=repr(e))
rows=list(existing.values())
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 for i,r in enumerate(pool.map(get,[ep for ep in ids if ep not in existing]),1):
  rows.append(r)
  if i%10==0 or 'error' in r:print(i,len(ids)-len(existing),r['ep'],r.get('margin',r.get('error','')),flush=True)
  with open('submissions/submission_58/runs/official_all_index.json','w',encoding='utf-8') as fo:json.dump(rows,fo,ensure_ascii=False,indent=2)
print('done',len(rows),'losses',sum(x.get('margin',0)<0 for x in rows),'errors',sum('error' in x for x in rows),flush=True)
