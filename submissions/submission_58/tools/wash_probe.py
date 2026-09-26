import json,sys
sys.stdout.reconfigure(encoding='utf-8')
for ep in [int(x) for x in sys.argv[1:]]:
 d=json.load(open(f'submissions/submission_58/runs/official_replays/episode-{ep}-replay.json'));st=d['steps'];s=d['info']['TeamNames'].index('abozten');o=1-s;hits=[]
 for t in range(145,720):
  p=t-1
  if p%4 or p%24==0:continue
  prev=st[p][s]['observation'];curr=st[t][s]['observation'];a=st[t][s]['action']['market']
  buy=sum(int(z[2]) for z in a if len(z)>2 and z[:2]==['BUY_PRODUCT','WHEAT']);sell=sum(int(z[2]) for z in a if len(z)>2 and z[:2]==['SELL','WHEAT'])
  if buy<40:continue
  demand=sum(z in ('BAKERY','BRUNCH_SPOT','FARMERS_MARKET','ICE_CREAM_SHOP','PIZZA_SHOP') for z in curr['town']['unlocked_shops'])
  x=curr['market']['inventory']['WHEAT']-prev['market']['inventory']['WHEAT']+buy-sell+demand
  cash=curr['farms'][o]['money']-prev['farms'][o]['money']
  if abs(x)<=1 and 40<=cash<=220:hits.append((p,round(cash)))
 trigger=next((h[0] for h in hits if sum(h[0]-48<=z[0]<=h[0] for z in hits)>=4),None)
 print(ep,d['info']['TeamNames'][o],d['rewards'][s]-d['rewards'][o],len(hits),trigger,hits[:12],flush=True)
