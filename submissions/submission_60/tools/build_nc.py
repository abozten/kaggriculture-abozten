#!/usr/bin/env python3
"""Sub 58 with a non-clone route switch at day 6.

    python submissions/submission_60/tools/build_nc.py NAME [NAME ...]

At step 144 sub 58 picks a route tape from the first two shops. Here it first compares the rival's
farm with ours (tile kind and crop/animal, weeds ignored). Every clone of our tape family has the
same layout as ours at day 6 (distance 0-1 on all 137 official games); rivals with their own plan
differ on 8-20 tiles from day 1. When the distance is >= _S60_GATE the pick comes from the
non-clone table instead; otherwise sub 58 is unchanged.

  nc<ID>        non-clone worlds forced to route ID (clone worlds unchanged)
  nct_<file>    non-clone table runs/<file>.json: {"pairs": {"S1|S2": route}, "default": route|null}
Output: submissions/submission_60/build/NAME/main.py
"""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
BASE = os.path.join(ROOT, 'submissions', 'submission_58', 'dist', 'main.py')
OLD = """def _s58_pick(observation, step, state):
    shops = tuple((_get(_get(observation, 'town', {}), 'unlocked_shops', []) or []))
    if _S58_FORCE is not None:
        return _S58_FORCE
"""
NEW = """_S60_GATE = 4
_S60_NC_FORCE = %(force)r
_S60_NC_PAIRS = %(pairs)r
_S60_NC_DEFAULT = %(default)r
def _s60_sig(t):
    if not isinstance(t, dict) or t.get('kind') == 'WEED':
        return 'L' if t == 'LOCKED' else None
    return (t.get('kind'), t.get('crop') or t.get('animal'))
def _s60_distance(observation):
    me = int(observation['player'])
    a = observation['farms'][me]['tiles']
    b = observation['farms'][1 - me]['tiles']
    return sum(_s60_sig(a[y][x]) != _s60_sig(b[y][x]) for y in range(len(a)) for x in range(len(a[y])))
def _s58_pick(observation, step, state):
    shops = tuple((_get(_get(observation, 'town', {}), 'unlocked_shops', []) or []))
    try:
        state['s60_dist'] = _s60_distance(observation)
    except Exception:
        state['s60_dist'] = 0
    if state['s60_dist'] >= _S60_GATE:
        state['s60_nc'] = True
        if _S60_NC_FORCE is not None:
            return _S60_NC_FORCE
        r = _S60_NC_PAIRS.get('|'.join(shops[:2]), _S60_NC_DEFAULT)
        if r is not None:
            return r
    if _S58_FORCE is not None:
        return _S58_FORCE
"""


def build(name):
    src = open(BASE, encoding='utf-8').read()
    assert src.count(OLD) == 1
    force, pairs, default = None, {}, None
    if name.startswith('nct_'):
        spec = json.load(open(os.path.join(ROOT, 'submissions', 'submission_60', 'runs', name[4:] + '.json')))
        pairs, default = spec.get('pairs', {}), spec.get('default')
    elif name.startswith('nc'):
        force = int(name[2:])
    else:
        raise SystemExit('unknown variant ' + name)
    src = src.replace(OLD, NEW % dict(force=force, pairs=pairs, default=default), 1)
    d = os.path.join(ROOT, 'submissions', 'submission_60', 'build', name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src)
    return d


if __name__ == '__main__':
    for n in sys.argv[1:]:
        print(build(n))
