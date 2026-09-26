import sys,json,os,contextlib,io
sys.path.insert(0,'submissions/submission_55/tools')
import fieldscan as F
D=json.load(open('submissions/submission_58/runs/official_replays/episode-%s-replay.json'%sys.argv[1]))
s=D['info']['TeamNames'].index('abozten');r=1-s;obs=dict(D['steps'][0][r]['observation']);obs.setdefault('step',0);want=D['steps'][1][r]['action']
print('wanted',want,flush=True)
C=dict(F.CANDS)
for name,p in C.items():
 try:
  ag=F.load(name,p)
  with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):a=ag(obs,D['configuration'])
  eq=a==want
  print(name,'exact',eq,'farmer',a.get('farmer'),'hands',a.get('hands'),'market',a.get('market'),flush=True)
 except Exception as e:print(name,'ERR',repr(e)[:100],flush=True)
