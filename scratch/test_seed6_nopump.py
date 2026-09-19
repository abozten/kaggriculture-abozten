import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scratch.duel_v31 import get_engine, load_module, Attr
import copy
import types

g = get_engine()
cfg = Attr({'episodeSteps': 720})

for seed in [6, 143, 43]:
    for seat in (0, 1):
        env = Attr(configuration=cfg, info={'seed': seed}, done=False)
        state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
        g['_initialize'](state, env)

        code = open('submissions/submission_31/main.py', 'r').read()
        code_nopump = code.replace("result = _sub31_pump(obs, result, state)", "pass")
        mod_nopump = types.ModuleType('m_nopump')
        exec(code_nopump, mod_nopump.__dict__)

        m1 = load_module('submissions/submission_30/tests/other_v94/main.py', f'm1_{seed}_{seat}')

        agents = [mod_nopump, m1] if seat == 0 else [m1, mod_nopump]

        for t in range(719):
            for s in (0, 1):
                state[s].observation.step = t
                state[s].action = agents[s].agent(copy.deepcopy(state[s].observation), cfg)
            g['interpreter'](state, env)

        c0 = state[0].observation.farms[seat]['money']
        c1 = state[0].observation.farms[1 - seat]['money']
        print(f"Seed {seed} Seat {seat} (NO PUMP) -> V31: {c0:.0f}, V94: {c1:.0f}, Margin: {c0 - c1:+.0f}")
