#!/usr/bin/env python3
"""Build end-game option variants of sub 62 (days 18-29 only; identical play before step 432).

    python submissions/submission_63/tools/eg_build.py NAME [NAME ...]

  base   sub 62 dist unchanged (the control)
  dS dM dW dE dF   dump: every turn from step 432 to 711 sell all remaining shed stock of
         STRAWBERRY / MILK / WOOL / EGG / MELON (after the parent's own orders)
  dall   dump all five premium items
  h01    premium SELLs the parent issues at hour 0 (the glut) move to hour 1, right after the
         town drain; days 18-28
  nh28 nh29   no HIRE orders from day 28 / 29
  gM     dM only while sub 62's px racer gate is armed (_PX_REPORT['dumper_step'] >= 0)
  fr4    dM only when, at step 432, the px layer has counted >= 4 rival front-runs (fr_n);
         decided once, read before the parent acts at step 432 (matches eg_probe)
Output: submissions/submission_63/build/NAME/main.py
"""
import os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
BASE = os.path.join(ROOT, 'submissions', 'submission_62', 'dist', 'main.py')
OUT = os.path.join(ROOT, 'submissions', 'submission_63', 'build')

DUMP = dict(dS=('STRAWBERRY',), dM=('MILK',), dW=('WOOL',), dE=('EGG',), dF=('MELON',),
            dall=('STRAWBERRY', 'MILK', 'WOOL', 'EGG', 'MELON'))

LAYER = """

# ---------------------------------------------------------------------------
# sub 63 EG: end-game option %(name)s (post-processes market orders from step 432 only).
# ---------------------------------------------------------------------------
_EG_DUMP = %(dump)r
_EG_H01 = %(h01)r
_EG_NOHIRE_FROM = %(nohire)r
_EG_GATED = %(gated)r        # dump only while the px racer gate is armed
_EG_FR_MIN = %(fr_min)r       # dump only if fr_n >= this at step 432 (decided once)
_EG_FROM, _EG_TO = 432, 711
_EG_PREMIUM = ('STRAWBERRY', 'MILK', 'WOOL', 'EGG', 'MELON')
_EG_REPORT = dict(eg_dumped=0, eg_moved=0, eg_hires_cut=0, eg_errors=0)
_EG_STATE = {}
_EG_PARENT = agent


def agent(observation, configuration=None):
    try:
        if _EG_FR_MIN is not None and int(observation['step']) >= _EG_FROM and 'fr_on' not in _EG_STATE:
            _EG_STATE['fr_on'] = _PX_REPORT.get('fr_n', 0) >= _EG_FR_MIN
            _EG_REPORT['eg_fr_on'] = int(_EG_STATE['fr_on'])
    except Exception:
        _EG_REPORT['eg_errors'] += 1
    action = _EG_PARENT(observation, configuration)
    try:
        step = int(observation['step'])
        if step < _EG_FROM or step > _EG_TO:
            return action
        orders = action.setdefault('market', [])
        if _EG_NOHIRE_FROM is not None and step >= _EG_NOHIRE_FROM:
            n = len(orders)
            orders[:] = [o for o in orders if not (o and o[0] == 'HIRE')]
            _EG_REPORT['eg_hires_cut'] += n - len(orders)
        hour = step %% 24
        if _EG_H01 and step < 696:
            if hour == 0:
                moved = {}
                keep = []
                for o in orders:
                    if o and o[0] == 'SELL' and len(o) > 2 and o[1] in _EG_PREMIUM:
                        moved[o[1]] = moved.get(o[1], 0) + int(o[2])
                    else:
                        keep.append(o)
                orders[:] = keep
                _EG_STATE['moved'] = moved
                _EG_REPORT['eg_moved'] += sum(moved.values())
            elif hour == 1 and _EG_STATE.get('moved'):
                moved = _EG_STATE.pop('moved')
                stock = projected_shed(action, FarmView(observation))
                for item, n in moved.items():
                    sold = sum(int(o[2]) for o in orders if o and o[0] == 'SELL' and len(o) > 2 and o[1] == item)
                    k = min(n, stock.get(item, 0) - sold)
                    if k > 0 and len(orders) < 10:
                        orders.append(['SELL', item, k])
        if _EG_DUMP and (not _EG_GATED or _PX_REPORT.get('dumper_step', -1) >= 0) and _EG_STATE.get('fr_on', True):
            stock = projected_shed(action, FarmView(observation))
            for item in _EG_DUMP:
                sold = sum(int(o[2]) for o in orders if o and o[0] == 'SELL' and len(o) > 2 and o[1] == item)
                k = stock.get(item, 0) - sold
                if k > 0 and len(orders) < 10:
                    orders.append(['SELL', item, k]); _EG_REPORT['eg_dumped'] += k
    except Exception:
        _EG_REPORT['eg_errors'] += 1
    return action


agent.telemetry = _EG_REPORT
agent = globals().pop('agent')
"""


def src_for(name):
    src = open(BASE, encoding='utf-8').read()
    if name == 'base':
        return src
    if name in DUMP:
        cfg = dict(dump=DUMP[name], h01=False, nohire=None, gated=False, fr_min=None)
    elif name == 'gM':
        cfg = dict(dump=('MILK',), h01=False, nohire=None, gated=True, fr_min=None)
    elif name == 'fr4':
        cfg = dict(dump=('MILK',), h01=False, nohire=None, gated=False, fr_min=4)
    elif name == 'h01':
        cfg = dict(dump=(), h01=True, nohire=None, gated=False, fr_min=None)
    elif name in ('nh28', 'nh29'):
        cfg = dict(dump=(), h01=False, nohire=24 * int(name[2:]), gated=False, fr_min=None)
    else:
        raise SystemExit('unknown variant ' + name)
    return src + LAYER % dict(name=name, **cfg)


if __name__ == '__main__':
    for n in sys.argv[1:]:
        d = os.path.join(OUT, n)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src_for(n))
        print('built', n)
