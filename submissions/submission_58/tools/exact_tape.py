import contextlib,io,json,os,pickle,sys
sys.path.insert(0,'.')
import fastsim
from kaggle_environments.envs.kaggriculture import kaggriculture as K
ROOT='submissions/submission_58'
def load(path):
 ns={};exec(compile(open(path,encoding='utf-8').read(),path,'exec'),ns)
 return ns['agent']
def run(ep,variant):
 d=json.load(open(f'{ROOT}/runs/official_replays/episode-{ep}-replay.json'))
 s=d['info']['TeamNames'].index('abozten'); rival=1-s
 path=(variant if os.path.isfile(variant) else
       f'{ROOT}/'+('dist/main.py' if variant=='base' else f'build/{variant}/main.py'))
 ag=load(path)
 with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
  state,env=fastsim.new_state(d['info']['seed'],720)
  for t in range(1,720):
   state[s].action=ag(pickle.loads(pickle.dumps(fastsim.agent_view(state,s),pickle.HIGHEST_PROTOCOL)))
   state[rival].action=d['steps'][t][rival]['action']
   K.interpreter(state,env);state[0].observation.step=t
 m=[state[0].observation.farms[i]['money'] for i in (0,1)]
 return dict(ep=ep,variant=variant,seat=s,recorded=d['rewards'],m=m,margin=m[s]-m[rival],shops=list(state[0].observation.town['unlocked_shops']))
if __name__=='__main__':
 ep=int(sys.argv[1])
 for var in (sys.argv[2:] or ('base','wash_guard_both')):
  try:print(json.dumps(run(ep,var)),flush=True)
  except Exception as e:print('ERROR',ep,var,repr(e),flush=True)
