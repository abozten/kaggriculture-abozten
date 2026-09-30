"""Weight soup of worker_hybrid (parent) and dsmT: net = (1-a)*parent + a*dsmT, tau recalibrated on DSM-T calibration games.
    python experiments/sub67_dsmT/soup.py A NAME   -> runs/NAME.pt, packages/NAME/main.py"""
import os, sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; EBC = ROOT / 'experiments' / 'sub67_entitybc'
os.environ.setdefault('S67_SRC', str(EBC / 'src')); os.environ.setdefault('S67_NSTYLE', '32'); sys.path.insert(0, str(EBC))
import torch
import base_bc as B, entity_bc as E
a, name = float(sys.argv[1]), sys.argv[2]
P = torch.load(EBC / 'worker_tokens' / '1bd911a1879498de' / 'worker_hybrid.pt', map_location='cuda', weights_only=False)
D = torch.load(HERE / 'runs' / 'dsmT.pt', map_location='cuda', weights_only=False)
net = {k: ((1 - a) * P['net'][k].float() + a * v.float()).to(v.dtype) if v.is_floating_point() else v for k, v in D['net'].items()}
d = E.Data(str(ROOT / 'submissions' / 'submission_67' / 'data6_dsmT'), dev='cuda',
           restyle={(json.loads(l)['ep'], json.loads(l)['seat']): 0 for l in open(ROOT / 'submissions/submission_67/data6_dsmT/index.jsonl', encoding='utf-8')}, target_style=0)
m = E.Model(D['cfg'], D['ng']).cuda(); m.load_state_dict(net)
cfg = D['cfg']
ev = E.evaluate(m, d, cfg, 256)
cal_ev, p, t = E.evaluate(m, d, cfg, 256, calibration=True)
tau = B.calibrate(p, t)
out = HERE / 'runs' / (name + '.pt')
E.atomic_torch(out, dict(D, net=m.state_dict(), tau=tau))
E.export(out, HERE / 'packages' / name / 'main.py')
print(name, 'a', a, 'val', json.dumps(ev), flush=True)
print(name, 'parity', json.dumps(E.parity(out, d)), flush=True)
