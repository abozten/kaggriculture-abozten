"""Item-level diff of two candidates vs the same opponent on one seed (seat 0).  python tools/diag2.py A B OPP SEED"""
import sys, contextlib, io, json
sys.path.insert(0, '../submission_53/tools'); sys.path.insert(0, '../submission_51/tools')
import gauntlet, anatomy
from kaggle_environments import make
A, B, OPP, SEED = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
anatomy._instrument()
res = {}
for cand in (A, B):
    gauntlet._CACHE.clear(); anatomy._LEDGER.clear()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make('kaggriculture', configuration={'seed': SEED, 'episodeSteps': 720}, debug=False)
        env.run([gauntlet._agent(cand), gauntlet._agent(OPP)])
    st = json.loads(json.dumps(env.steps))
    led = {k: v for k, v in anatomy._LEDGER.items()}
    res[cand] = (anatomy.seat(st, 0), anatomy.seat(st, 1), led, st)
for k in ('money', 'opp_money'):
    print(k, res[A][0][k], res[B][0][k])
keys = sorted({(p, op, it) for c in (A, B) for (p, op, it) in res[c][2]})
print('%-28s %10s %10s %8s' % ('ledger (seat,op,item)', A, B, 'diff'))
for k in keys:
    a = sum(res[A][2].get(k, [[0], [0]])[1]); b = sum(res[B][2].get(k, [[0], [0]])[1])
    ua = sum(res[A][2].get(k, [[0], [0]])[0]); ub = sum(res[B][2].get(k, [[0], [0]])[0])
    if abs(a - b) > 50: print('%-28s %10.0f %10.0f %+8.0f   units %d -> %d' % (str(k), a, b, b - a, ua, ub))
for sp in ('COW', 'SHEEP', 'GOOSE'):
    print(sp, 'produced', [res[c][0]['animals'].get(sp, {}).get('produced') for c in (A, B)], 'cap_waste', [res[c][0]['animals'].get(sp, {}).get('cap_waste') for c in (A, B)], 'max', [res[c][0]['animals'].get(sp, {}).get('max_count') for c in (A, B)])
print('hires', [sum(res[c][0]['hires_by_day']) for c in (A, B)])
print('planted', {c: {k: sum(v) for k, v in res[c][0]['planted'].items()} for c in (A, B)})
