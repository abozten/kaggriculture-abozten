import sys,json
sys.path.insert(0,'submissions/submission_51/tools')
from anatomy import market_cash
for ep in sys.argv[1:]:
 d=json.load(open(f'submissions/submission_58/runs/official_replays/episode-{ep}-replay.json'));s=d['info']['TeamNames'].index('abozten'); mc,stats=market_cash(d['steps']);print('\n',ep,d['info']['TeamNames'],d['rewards'],'stats',stats)
 for p in (s,1-s):
  print('seat',p)
  for k,v in sorted(mc[p].items(),key=lambda x:-abs(sum(x[1][1]))):
   print(k,sum(v[0]),sum(v[1]),'daycash',[(i,round(v[1][i])) for i in range(30) if abs(v[1][i])>1000])
