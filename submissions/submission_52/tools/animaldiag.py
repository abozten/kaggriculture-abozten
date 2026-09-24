"""Animal output audit for farm.py on a replay's plan/world: per production event, units produced
vs the maximum (1 + banked care, capped), and why bonus was lost (unfed on production day, cap,
days not cared). Also per-day fed/cared counts at the end of day.

    python submissions/submission_52/tools/animaldiag.py REPLAY TEAM [rival=cha22] [seat_agent=farm|NAME]
"""
import collections, contextlib, copy, importlib, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, 'submissions/submission_52/src'); sys.path.insert(0, 'submissions/submission_52/tools'); sys.path.insert(0, 'scratch/sub52')
import refplan
from tapeplan import plan_from_steps
from gauntlet52 import gauntlet as G
G.AGENTS.setdefault('cha22', 'other_people/cha22/main.py')
from kaggle_environments import make
import kaggle_environments.envs.kaggriculture.kaggriculture as K

path, team = sys.argv[1], sys.argv[2]
rival = sys.argv[3] if len(sys.argv) > 3 else 'cha22'
who = sys.argv[4] if len(sys.argv) > 4 else 'farm'
r = json.load(open(path, encoding='utf-8'))
k = next(i for i, n in enumerate(r['info']['TeamNames']) if team in n)
st = r['steps']
refplan.force_shops(K, list(st[-1][0]['observation']['town']['unlocked_shops']))
TRACE = []
ev = collections.Counter(); byday = collections.defaultdict(collections.Counter)
orig = K._daily_refresh_animals


def refresh(farm, day):
    pre = {}
    for y, row in enumerate(farm['tiles']):
        for x, t in enumerate(row):
            if isinstance(t, dict) and 'animal' in t:
                pre[(x, y)] = copy.deepcopy(t)
    orig(farm, day)
    if farm is not STATE['farms'][0]:
        return
    for (x, y), t in pre.items():
        a = K.ANIMALS[t['animal']]; sp = t['animal'][:2]
        byday[day][sp + '_n'] += 1; byday[day][sp + '_fed'] += t['fed_today']; byday[day][sp + '_cared'] += t['cared_today']
        dsf = day + 1 - t['placed_day'] - a['first_yield_day']
        if dsf >= 0 and dsf % a['interval'] == 0:
            ev[sp + '_prod'] += 1
            bank = t.get('pending_care_bonus', 0)
            now = farm['tiles'][y][x]
            got = (now.get('yield_units', 0) - t['yield_units']) if 'animal' in now else 0
            ev[sp + '_units'] += got
            ev[sp + '_bank'] += bank
            if not t['fed_today']:
                ev[sp + '_lost_unfed_bank'] += bank
            else:
                ev[sp + '_lost_cap'] += 1 + bank - got
            ev[sp + '_max'] += 1 + a['interval'] if dsf > 0 else 1 + a['first_yield_day']


K._daily_refresh_animals = refresh
STATE = {}
_eod = K._end_of_day


def end_of_day(state, env, day):
    STATE['farms'] = state[0].observation.farms       # the env holds its own interpreter reference
    return _eod(state, env, day)


K._end_of_day = end_of_day
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    if who == 'farm':
        import farm; importlib.reload(farm)
        farm.PLAN = plan_from_steps(refplan._ns(st), seat=k)
        base = farm.agent

        def A(obs, cfg=None, _b=base):
            a = _b(obs, cfg)
            if obs['player'] == 0:
                d, h = obs['day'], obs['hour']
                pv = obs['private']
                held = pv['shed'].get('WHEAT', 0) + sum(i.get('WHEAT', 0) for i in pv['inventories'])
                if h in (1, 12):
                    byday[d][f'wheat_h{h}'] = held
                if h == 1:
                    byday[d]['money_h1'] = int(obs['farms'][0]['money'])
                    byday[d]['units'] = 1 + len(obs['farms'][0]['hands'])
                for u in [a.get('farmer')] + list(a.get('hands') or []):
                    if u and u[0] == 'FEED':
                        byday[d]['feed_ops'] += 1
                if h == 23 and d in (13, 17, 18, 20, 25):
                    F = farm._FARMS.get(0)
                    f = obs['farms'][0]
                    pos = [tuple(f['farmer'])] + [tuple(q) for q in f['hands']]
                    inroute = {q: u for u, rt in (F.routes or {}).items() for q in rt}
                    for y, row in enumerate(f['tiles']):
                        for x, t in enumerate(row):
                            if isinstance(t, dict) and t.get('animal') and not t['fed_today']:
                                u = inroute.get((x, y))
                                where = pos[u] if u is not None and u < len(pos) else None
                                wh = pv['inventories'][u].get('WHEAT', 0) if u is not None and u < len(pv['inventories']) else None
                                rest = len(F.routes.get(u, [])) if u is not None else None
                                TRACE.append(f'  d{d} h23 UNFED {t["animal"]} at {(x, y)} unfed_streak {t["consecutive_unfed"]} route unit {u} at {where} carrying wheat {wh} stops left {rest}; units {len(pos)} dropped {F.log.get("dropped_last")}')
                for o in a.get('market') or []:
                    if o[:2] == ['BUY_PRODUCT', 'WHEAT']:
                        byday[d]['wheat_buy_req'] += o[2]
            return a
    else:
        G._CACHE.clear(); A = G._agent(who)
    G._CACHE.clear()
    env = make('kaggriculture', configuration={'seed': r['info']['seed'], 'episodeSteps': 720}, debug=False)
    env.run([A, G._agent(rival)])
print(who, 'final', env.steps[-1][0].observation.farms[0]['money'])
for sp in ('GO', 'CO', 'SH'):
    if ev[sp + '_prod']:
        print(f"{sp}: productions {ev[sp+'_prod']} units {ev[sp+'_units']} (max if cared daily ~{ev[sp+'_max']})  banked {ev[sp+'_bank']}  lost: unfed-on-production {ev[sp+'_lost_unfed_bank']} cap {ev[sp+'_lost_cap']}")
for line in TRACE:
    print(line)
print('per day animals n/fed/cared at night:')
for d in sorted(byday):
    c = byday[d]
    print(d, ' '.join(f"{sp}:{c[sp+'_n']}/{c[sp+'_fed']}/{c[sp+'_cared']}" for sp in ('GO', 'CO', 'SH') if c[sp + '_n']),
          f"| units {c['units']} money_h1 {c['money_h1']} wheat h1 {c['wheat_h1']} h12 {c['wheat_h12']} buy_req {c['wheat_buy_req']} feed_ops {c['feed_ops']}")
