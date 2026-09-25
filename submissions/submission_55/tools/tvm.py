"""Per-item decomposition: top-12 vs 2400-2650 opponents (field scan) against sub 53 vs 2400-2650 opponents (ladder anatomy).
    python tools/tvm.py LB.csv runs/field_tvm.jsonl ../submission_53/runs/anat_sub53lad.jsonl"""
import csv, json, sys, statistics as S
sys.path.insert(0, 'tools')
from fieldreport import seat_stats
lb = {r['TeamName']: (float(r['Score']), int(r['Rank'])) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig'))}
top, topopp, us, usopp = [], [], [], []
for l in open(sys.argv[2], encoding='utf-8'):
    g = json.loads(l)
    if 'error' in g or 'error' in g['anat'][0]: continue
    for s in (0, 1):
        n, o = g['names'][s], g['names'][1 - s]
        if n in lb and lb[n][1] <= 12 and o in lb and 2400 <= lb[o][0] <= 2650:
            for k, lst in ((s, top), (1 - s, topopp)):
                a = g['anat'][k]; a['money'] = g['money'][k]; a['opp_money'] = g['money'][1 - k]; lst.append(seat_stats(a))
pairs = {}
for l in open(sys.argv[3], encoding='utf-8'):
    a = json.loads(l); pairs.setdefault(a['ep'], {})[a['label']] = a
for ep, p in pairs.items():
    if 'abozten' in p and len(p) == 2:
        o = next(k for k in p if k != 'abozten')
        if o in lb and 2400 <= lb[o][0] <= 2650:
            us.append(seat_stats(p['abozten'])); usopp.append(seat_stats(p[o]))
print('games: top-vs-mid %d, sub53-vs-mid %d' % (len(top), len(us)))
keys = ['money'] + [k for k in top[0] if k.startswith('sell$_')] + ['buy$_WHEAT', 'buy$_FERT', 'seeds$', 'animals$', 'n_GOOSE', 'n_COW', 'n_SHEEP', 'land_SW', 'land_SE', 'plant_TOMATO', 'plant_CARROT', 'plant_WHEAT', 'plant_STRAWBERRY', 'plant_MELON']
m = lambda L, k: S.mean(x[k] for x in L)
print('%-18s %10s %10s %10s | %10s %10s %10s' % ('', 'top', 'sub53', 'top-us', 'opp|top', 'opp|us', 'diff'))
for k in keys:
    print('%-18s %10.0f %10.0f %+10.0f | %10.0f %10.0f %+10.0f' % (k, m(top, k), m(us, k), m(top, k) - m(us, k), m(topopp, k), m(usopp, k), m(topopp, k) - m(usopp, k)))
for it in ('STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'TOMATO', 'CARROT', 'WHEAT', 'FERTILIZER'):
    pr = lambda L: sum(x['sell$_' + it] for x in L) / max(1, sum(x['sellu_' + it] for x in L))
    u = lambda L: m(L, 'sellu_' + it)
    print('%-18s units %6.0f %6.0f   price %6.1f %6.1f | opp units %6.0f %6.0f  price %6.1f %6.1f' % (it, u(top), u(us), pr(top), pr(us), u(topopp), u(usopp), pr(topopp), pr(usopp)))
