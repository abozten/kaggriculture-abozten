#!/usr/bin/env python3
"""Build sub 59 candidate agents into submissions/submission_59/build/<name>/main.py.

    python submissions/submission_59/tools/build.py dsmraw <ep> [<ep> ...]
        chassis + one DSM seat's recorded actions as a single route (hand_align, weed_repair)

Tapes come from scratch/dsm_bc/tapes/<ep>.json.gz. steps[t].action answers obs t-1, so the
route action for obs step s is actions[s + 1][seat].
"""
import base64, gzip, json, os, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(SUB))
TAPES = os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes')


def dsm_tape(ep, seat=None):
    t = json.load(gzip.open(os.path.join(TAPES, '%s.json.gz' % ep), 'rt', encoding='utf-8'))
    s = t['dsm_seat'] if seat is None else seat
    if isinstance(s, list):
        s = s[0]
    acts = t['actions']
    return [acts[i + 1][s] if i + 1 < len(acts) else {'farmer': ['PASS'], 'hands': [], 'market': []}
            for i in range(719)], t


def ghost(meta, seat):
    """Replay the recorded game. Returns (positions, fills): unit positions [farmer, hands...] of
    `seat` at every obs step 0..718, and per obs step the market units that actually filled
    ({(op, item): n}, HIRE/BUY_LAND included)."""
    sys.path.insert(0, ROOT)
    import contextlib, io, fastsim
    from collections import Counter
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    c0, h0, l0 = K._commit_unit, K._do_hire, K._do_buy_land
    cur = {}

    def commit(op, item, price, farm, private, mk, cap=100):
        ok = c0(op, item, price, farm, private, mk, cap)
        if ok and farm is cur['farm']:
            cur['n'][(op, item)] += 1
        return ok

    def hire(farm, private, board_size, mult=1):
        n = farm['hires_today']
        h0(farm, private, board_size, mult)
        if farm is cur['farm'] and farm['hires_today'] > n:
            cur['n'][('HIRE', '')] += 1

    def land(farm, board_size):
        n = len(farm['unlocked_quadrants'])
        l0(farm, board_size)
        if farm is cur['farm'] and len(farm['unlocked_quadrants']) > n:
            cur['n'][('BUY_LAND', '')] += 1
    K._commit_unit, K._do_hire, K._do_buy_land = commit, hire, land
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            state, env = fastsim.new_state(meta['seed'], 720)
            acts = meta['actions']
            out, fills, money_path = [], [], []
            for step in range(1, 720):
                f = state[0].observation.farms[seat]
                out.append([list(f['farmer'])] + [list(p) for p in f['hands']])
                money_path.append(f['money'])
                for i, s in enumerate(state):
                    s.action = acts[step][i]
                cur['farm'] = f
                cur['n'] = Counter()
                K.interpreter(state, env)
                state[0].observation.step = step
                fills.append(dict(cur['n']))
            money = [state[0].observation.farms[i]['money'] for i in (0, 1)]
    finally:
        K._commit_unit, K._do_hire, K._do_buy_land = c0, h0, l0
    assert money == meta['money'], (money, meta['money'])
    return out, fills, money_path


def clean(tape, fills):
    """Trim each step's BUY_*/HIRE/BUY_LAND orders to what filled in the recorded game."""
    out = []
    for s, a in enumerate(tape):
        left = dict(fills[s]) if s < len(fills) else {}
        m = []
        for o in a.get('market') or []:
            if not o:
                continue
            op = o[0]
            if op in ('HIRE', 'BUY_LAND'):
                if left.get((op, ''), 0) > 0:
                    left[(op, '')] -= 1
                    m.append(list(o))
            elif op in ('BUY_SEED', 'BUY_PRODUCT', 'BUY_ANIMAL') and len(o) >= 3:
                n = min(int(o[2]), left.get((op, o[1]), 0))
                if n > 0:
                    left[(op, o[1])] -= n
                    m.append([op, o[1], n])
            else:
                m.append(list(o))
        out.append(dict(a, market=m))
    return out


def blob(obj):
    return base64.b85encode(zlib.compress(json.dumps(obj, separators=(',', ':')).encode(), 9)).decode()


def write(name, body):
    d = os.path.join(SUB, 'build', name)
    os.makedirs(d, exist_ok=True)
    src = open(os.path.join(SUB, 'src', 'chassis.py'), encoding='utf-8').read()
    with open(os.path.join(d, 'main.py'), 'w', encoding='utf-8') as f:
        f.write(src + '\n\nimport base64, json, zlib\n' + body)
    print('built', name)


def build_dsmraw(ep):
    tape, meta = dsm_tape(ep)
    body = (
        "_ROUTES={0: json.loads(zlib.decompress(base64.b85decode('%s')))}\n" % blob(tape) +
        "_IMPL=make_agent(_ROUTES, hand_align=True, weed_repair=True, sell_lead=False, front_run=False,\n"
        "                 budget_guard=False, room_guard=False, clamp_sells=False, dead_stock=False,\n"
        "                 terminal_liquidation=False)\n"
        "def agent(observation, configuration=None):\n"
        "    return _IMPL(observation, configuration)\n")
    write('dsmraw_%s' % ep, body)


def build_rte(name, eps, rte=None, settings=None, seat=None):
    """RTE agent over one or more DSM tapes; route = index into eps; router picks route 0 (single
    tape) for now. seat: replay that seat instead of DSM's (proxy of DSM's opponent)."""
    routes, ghosts, recm = {}, {}, {}
    for k, ep in enumerate(eps):
        tape, meta = dsm_tape(ep, seat)
        if seat is None:
            seat = meta['dsm_seat'] if not isinstance(meta['dsm_seat'], list) else meta['dsm_seat'][0]
        pos, fills, mp = ghost(meta, seat)
        routes[k] = clean(tape, fills)
        ghosts[k] = pos
        recm[k] = mp
    rte_src = open(os.path.join(SUB, 'src', 'rte.py'), encoding='utf-8').read()
    data = blob(dict(routes=routes, ghosts=ghosts, recm=recm))
    body = (rte_src + "\n_DATA=json.loads(zlib.decompress(base64.b85decode('%s')))\n" % data +
            "_ROUTES={int(k): v for k, v in _DATA['routes'].items()}\n"
            "_GHOSTS={int(k): v for k, v in _DATA['ghosts'].items()}\n"
            "_RECM={int(k): v for k, v in _DATA['recm'].items()}\n"
            "_IMPL_C=RTE(_ROUTES, _GHOSTS, settings=%r, rte=%r, recm=_RECM)\n" % (settings or {}, rte or {}) +
            "def agent(observation, configuration=None):\n"
            "    try:\n"
            "        return _IMPL_C.act(observation, configuration)\n"
            "    except Exception:\n"
            "        return {'farmer': ['PASS'], 'hands': [], 'market': []}\n")
    write(name, body)


def build_lib(name, subs, rte=None, keep=0.03, settings=None, only=None, tag=None):
    """LibRTE over every package in scratch/dsm_bc/lib from `subs`."""
    import glob
    code = {'EMPTY': '.', 'LOCKED': '#', 'WEED': 'w', 'WHEAT': 'W', 'CARROT': 'C', 'TOMATO': 'T', 'STRAWBERRY': 'S',
            'MELON': 'M', 'GOOSE': 'g', 'COW': 'c', 'SHEEP': 's', 'COOP0': 'o', 'PASTURE0': 'p'}
    blobs, meta = {}, {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'scratch', 'dsm_bc', 'lib', '*.json.gz'))):
        pkg = json.load(gzip.open(p, 'rt', encoding='utf-8'))
        if pkg['sub'] not in subs:
            continue
        k = '%d_%d' % (pkg['ep'], pkg['seat'])
        if only is not None and k not in only:
            continue
        blobs[k] = blob(dict(tape=pkg['tape'], ghost=pkg['ghost'], recm=pkg['recm']))
        meta[k] = dict(shops=pkg['shops'], margin=pkg['margin'], money=pkg['money'],
                       m144={str(t): pkg['recm'][t] for t in range(24, 719, 24)},
                       tag=int(tag is not None and k in tag),
                       grids={str(d): ''.join(code.get(c, '?') for row in g for c in row) for d, g in pkg['grids'].items()})
    rte_src = open(os.path.join(SUB, 'src', 'rte.py'), encoding='utf-8').read()
    body = (rte_src + "\n_BLOBS=%r\n" % blobs +
            "_META=json.loads(zlib.decompress(base64.b85decode('%s')))\n" % blob(meta) +
            "_IMPL_C=LibRTE(_BLOBS, _META, rte=%r, keep=%r)\n" % (rte or {}, keep) +
            "def agent(observation, configuration=None):\n"
            "    try:\n"
            "        return _IMPL_C.act(observation, configuration)\n"
            "    except Exception:\n"
            "        return {'farmer': ['PASS'], 'hands': [], 'market': []}\n")
    write(name, body)
    print('tapes', len(blobs))


if __name__ == '__main__':
    kind = sys.argv[1]
    if kind == 'dsmraw':
        for ep in sys.argv[2:]:
            build_dsmraw(ep)
    elif kind == 'lib':   # lib NAME SUB[,SUB] [json rte-settings] [keep]
        build_lib(sys.argv[2], set(int(x) for x in sys.argv[3].split(',')),
                  json.loads(sys.argv[4]) if len(sys.argv) > 4 else None,
                  float(sys.argv[5]) if len(sys.argv) > 5 else 0.03,
                  json.loads(sys.argv[6]) if len(sys.argv) > 6 else None,
                  set(json.load(open(os.environ['LIB_ONLY']))) if os.environ.get('LIB_ONLY') else None,
                  set(json.load(open(os.environ['LIB_TAG']))) if os.environ.get('LIB_TAG') else None)
    elif kind == 'rte':   # rte NAME EP[,EP...] [json rte-settings]
        build_rte(sys.argv[2], [int(e) for e in sys.argv[3].split(',')],
                  json.loads(sys.argv[4]) if len(sys.argv) > 4 else None)
