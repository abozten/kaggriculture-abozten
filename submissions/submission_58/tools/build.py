#!/usr/bin/env python3
"""Build sub 58 router variants of nr4 (= sub 54 dist, byte-identical to submission_53/build/nr4).

    python submissions/submission_58/tools/build.py NAME [NAME ...]

  x<NAME>       NAME plus tools/speed_patch.py (output-identical)
  rf<ID>        route ID forced from step 144 (the day-27 switch to route 2 kept)
  tb_<file>     route table from runs/<file>.json: {"pairs": {"S1|S2": route}, "stages": [...]}
                (stages: [{"step": s, "from": [routes], "by": "S1|S2|S3...", "table": {...}}])
Output: submissions/submission_58/build/NAME/main.py (registered in gauntlet.py as NAME).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
BASE = os.path.join(ROOT, 'submissions', 'submission_54', 'dist', 'main.py')
HOOK = "        state['day6']=True\n"

PICK = r'''
_S58_FORCE = %(force)r
_S58_PAIRS = %(pairs)r
_S58_STAGES = %(stages)r
def _s58_pick(observation, step, state):
    shops = tuple((_get(_get(observation, 'town', {}), 'unlocked_shops', []) or []))
    if _S58_FORCE is not None:
        return _S58_FORCE
    return _S58_PAIRS.get('|'.join(shops[:2]), state.get('route'))
def _s58_stage(observation, step, state):
    """Later re-routing among tapes that are identical up to the stage step."""
    if step >= 648:
        return
    shops = tuple((_get(_get(observation, 'town', {}), 'unlocked_shops', []) or []))
    for i, sg in enumerate(_S58_STAGES):
        if step >= sg['step'] and not state.get('s58_%%d' %% i) and state.get('route') in sg['from']:
            state['s58_%%d' %% i] = True
            r = sg['table'].get('|'.join(shops[:sg['n']]))
            if r is not None:
                state['route'] = r
'''


def build(name):
    src = open(BASE, encoding='utf-8').read()
    out_name = name
    fast = name.startswith('x')          # x<variant>: same variant + output-identical speed patch
    if fast:
        name = name[1:]
    assert src.count(HOOK) == 1 and src.count('def _router(') == 1
    force, pairs, stages = None, {}, []
    if name.startswith('rf'):
        force = int(name[2:])
    elif name.startswith('tb_'):
        spec = json.load(open(os.path.join(ROOT, 'submissions', 'submission_58', 'runs', name[3:] + '.json')))
        pairs, stages = spec.get('pairs', {}), spec.get('stages', [])
    elif name != 'base58':
        raise SystemExit('unknown variant ' + name)
    src = src.replace('def _router(', PICK % dict(force=force, pairs=pairs, stages=stages) + 'def _router(', 1)
    src = src.replace(HOOK, "        state['route']=_s58_pick(observation,step,state)\n" + HOOK, 1)
    # stages run every step (cheap) before the day-27 switch
    src = src.replace("    if step>=648 and not state.get('day27'):", "    _s58_stage(observation,step,state)\n    if step>=648 and not state.get('day27'):", 1)
    if fast:
        import speed_patch
        src = speed_patch.apply(src)
    d = os.path.join(ROOT, 'submissions', 'submission_58', 'build', out_name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src)
    return d


if __name__ == '__main__':
    for n in sys.argv[1:]:
        print(build(n))
