import json,os
rows=json.load(open('submissions/submission_58/runs/official_all_index.json',encoding='utf-8'))
base='submissions/submission_58/runs/official_replays'
out=[]
for k,r in enumerate(x for x in rows if x.get('margin',0)<0):
 d=json.load(open(f'{base}/episode-{r["ep"]}-replay.json',encoding='utf-8'));st=d['steps'];s=r['seat'];o=1-s;hits=[]
 for t in range(145,720):
  p=t-1
  if p%4 or p%24==0:continue
  prev=st[p][s]['observation'];curr=st[t][s]['observation'];a=st[t][s]['action']['market']
  buy=sum(int(z[2]) for z in a if len(z)>2 and z[:2]==['BUY_PRODUCT','WHEAT']);sell=sum(int(z[2]) for z in a if len(z)>2 and z[:2]==['SELL','WHEAT'])
  if buy<40 or sell:continue
  demand=sum(z in ('BAKERY','BRUNCH_SPOT','FARMERS_MARKET','ICE_CREAM_SHOP','PIZZA_SHOP') for z in curr['town']['unlocked_shops'])
  x=curr['market']['inventory']['WHEAT']-prev['market']['inventory']['WHEAT']+buy-sell+demand
  cash=curr['farms'][o]['money']-prev['farms'][o]['money']
  if abs(x)<=1 and 40<=cash<=220:hits.append((t,round(cash)))
 trigger=next((h[0] for h in hits if sum(h[0]-48<=z[0]<=h[0] for z in hits)>=4),None)
 v=dict(ep=r['ep'],opponent=r['opponent'],margin=r['margin'],hits=len(hits),trigger=trigger,first=hits[:5])
 out.append(v)
 if trigger is not None or k%10==9:print(k+1,len([x for x in rows if x.get('margin',0)<0]),v,flush=True)
with open('submissions/submission_58/runs/wash_signals.json','w',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,indent=2)
print('triggered',sum(x['trigger'] is not None for x in out),flush=True)
