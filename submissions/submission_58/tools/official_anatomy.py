import glob,json,sys,os,collections
sys.path.insert(0,'submissions/submission_51/tools')
from anatomy import seat
root='submissions/submission_58/runs/official_replays'
files=[]
for f in glob.glob(root+'/episode-*-replay.json'):
 d=json.load(open(f)); n=d['info']['TeamNames'];s=n.index('abozten');m=d['rewards']; files.append((m[s]-m[1-s],f))
for margin,f in sorted(files)[:12]:
 d=json.load(open(f)); s=d['info']['TeamNames'].index('abozten');a=seat(d['steps'],s);b=seat(d['steps'],1-s)
 print('\n',os.path.basename(f),'seed',d['info']['seed'],'vs',d['info']['TeamNames'][1-s],'seat',s,'margin',margin,'shops',d['steps'][-1][0]['observation']['town']['unlocked_shops'])
 print('day money gaps:',[(i,round(a['money_by_day'][i]-b['money_by_day'][i])) for i in (2,5,9,14,19,24,29)])
 for tag,x in [('us',a),('opp',b)]:
  print(tag,'quads',x['quad_day'],'hires',[x['hires_by_day'][i] for i in (1,5,10,20)],'placed',{k:len(v) for k,v in x['placed'].items()},'mincash',x['cash_min_d2_5'])
  print(tag,'rev',{k:sum(v) for k,v in x['rev'].items()},'sold',{k:sum(v) for k,v in x['sold'].items()},'planted',{k:sum(v) for k,v in x['planted'].items()})
