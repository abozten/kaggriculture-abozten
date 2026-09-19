"""Observed-state harvest courier for mature ongoing crops and animal products.

Hired after the parent's morning workforce is complete; its index is confirmed
before use. It never replants, moves native workers, or changes feeding/watering.
"""
_COURIER_PARENT = agent
_COURIER_STATES = {}
_COURIER_REPORT = dict(hires=0, harvests=0, deposits=0, conflicts=0)
_COURIER_ITEMS = ('STRAWBERRY', 'WOOL', 'MILK')
_COURIER_MIN = 150


def _courier_distance(a, b):
    return abs(a[0]-b[0])+abs(a[1]-b[1])


def _courier_targets(obs, pos, hours, exclude):
    farm=obs['farms'][obs['player']]
    options=[]
    for y,row in enumerate(farm['tiles']):
        for x,tile in enumerate(row):
            if not isinstance(tile,dict) or tile.get('yield_units',0)<=0 or (x,y) in exclude:continue
            item=tile.get('crop') if tile.get('kind')=='PLANT' else {'COW':'MILK','SHEEP':'WOOL','GOOSE':'EGG'}.get(tile.get('animal'))
            if item not in _COURIER_ITEMS:continue
            if tile.get('kind')=='PLANT' and obs['day']-tile['planted_day']<10:continue
            dest=(x,y); home=_v219_home(dest)
            cost=_courier_distance(pos,dest)+_courier_distance(dest,home)+2
            value=int(tile['yield_units'])*int(obs['market']['prices'][item])
            if cost<=hours and obs['market']['prices'][item]>20:
                options.append((value/max(1,cost),value,dest,item))
    return sorted(options,reverse=True)


def agent(observation, configuration=None):
    result=_COURIER_PARENT(observation,configuration)
    obs=observation; seat=int(obs['player']); step=int(obs['step']);day,hour=divmod(step,24)
    if not 12<=day<29:return result
    farm=obs['farms'][seat]; invs=obs['private']['inventories']
    st=_COURIER_STATES.get(seat)
    if st is None or st['day']!=day or step<=st['last']:
        st=_COURIER_STATES[seat]=dict(day=day,last=-1,actor=None,pending=None)
    st['last']=step
    if st['pending'] is not None:
        actor=st.pop('pending');st['pending']=None
        if len(farm['hands'])==actor:st['actor']=actor
    workers=[result.get('farmer',['PASS']),*result.get('hands',[])]
    positions=[farm['farmer'],*farm['hands']]
    exclude=set()
    for i,c in enumerate(workers):
        if i<len(positions) and c==['HARVEST']:exclude.add(tuple(positions[i]))
    market=result.setdefault('market',[])
    if hour==4 and st['actor'] is None and len(market)<10:
        native=_IMPL.chassis.players[seat]
        future=_IMPL.chassis.routes[native['route']][step:(day+1)*24]
        if not any(o[:1]==['HIRE'] for a in future for o in a.get('market',[])) and not any(o[:1]==['HIRE'] for o in market):
            spawn=min(_SUB29_ACCESS,key=lambda p:sum(tuple(q)==p for q in positions))
            options=_courier_targets(obs,spawn,18,exclude)
            cost=_v219_fib(farm['hires_today'])*int((configuration or {}).get('farmHandCostMult',1))
            if options and options[0][1]>max(_COURIER_MIN,cost*3) and farm['money']>3000+cost:
                st['pending']=len(farm['hands'])+1
                market.append(['HIRE']);_COURIER_REPORT['hires']+=1
    actor=st['actor']
    if actor is None or actor>=len(positions):return result
    while len(workers)<len(positions):workers.append(['PASS'])
    # Never steal a worker claimed by a different extension.
    if workers[actor]!=['PASS']:
        _COURIER_REPORT['conflicts']+=1
        st['actor']=None
        return result
    pos=tuple(positions[actor]); inv=invs[actor]; home=_v219_home(pos)
    cargo={k:v for k,v in inv.items() if v>0 and k in _COURIER_ITEMS}
    command=['PASS']
    if cargo:
        command=_v219_walk(pos,home) or ['PLACE',max(cargo,key=lambda k:cargo[k]*obs['market']['prices'][k]),0]
        if command[0]=='PLACE':
            item=command[1];qty=min(cargo[item],max(0,100-sum(obs['private']['shed'].values())))
            command[2]=qty
            if qty>0 and len(market)<10:
                market.append(['SELL',item,qty]);_COURIER_REPORT['deposits']+=qty
    else:
        options=_courier_targets(obs,pos,24-hour,exclude)
        if options:
            target=options[0][2]
            command=_v219_walk(pos,target) or ['HARVEST']
            if command==['HARVEST']:_COURIER_REPORT['harvests']+=1
    workers[actor]=command
    result['farmer'],result['hands']=workers[0],workers[1:]
    return result


agent.telemetry=_COURIER_REPORT
agent=globals().pop('agent')
