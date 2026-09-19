import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scratch.duel_v31 import get_engine, load_module, Attr
import copy, types

g = get_engine()
cfg = Attr({'episodeSteps': 720})

def test_route(route_id, seed=6):
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    g['_initialize'](state, env)
    
    code = open('submissions/submission_31/main.py', 'r', encoding='utf-8').read()
    # Force route on day 6
    target_str = "state['route']=_V92_TABLE.get(shops,state['route'])"
    replacement_str = f"state['route']={route_id}"
    code_mod = code.replace(target_str, replacement_str)
    
    mod = types.ModuleType(f'mod_{route_id}')
    exec(code_mod, mod.__dict__)
    
    m1 = load_module('submissions/submission_30/tests/other_v94/main.py', f'm1_{route_id}_{seed}')
    
    for t in range(719):
        for s, m in enumerate([mod, m1]):
            state[s].observation.step = t
            state[s].action = m.agent(copy.deepcopy(state[s].observation), cfg)
        g['interpreter'](state, env)
    c0 = state[0].observation.farms[0]['money']
    c1 = state[0].observation.farms[1]['money']
    return c0, c1, c0 - c1

print('Baseline (Route 105):', test_route(105))
candidate_routes = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 100, 101, 103, 104, 105, 106, 107, 108, 110, 115, 120, 128]
for r in candidate_routes:
    c0, c1, diff = test_route(r)
    print(f"Route {r:3d}: V31={c0:.0f}, V94={c1:.0f}, Margin={diff:+.0f}")

