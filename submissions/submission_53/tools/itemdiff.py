"""Per-item revenue deltas (own / rival / margin) of CAND vs BASE on matching salelog games vs OPP.
    python tools/itemdiff.py BASE BASE.jsonl CAND CAND.jsonl OPP"""
import json, collections, sys
CASH = ("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL")


def load(f, cand, opp):
    out = {}
    for l in open(f):
        r = json.loads(l)
        if {r['a'], r['b']} != {cand, opp}:
            continue
        me = 0 if r['a'] == cand else 1
        rev = [collections.Counter(), collections.Counter()]; units = [collections.Counter(), collections.Counter()]
        for s in r['sales']:
            k = 0 if s[1] == me else 1
            rev[k][s[2]] += s[3]; units[k][s[2]] += 1
        out[(r['seed'], me)] = (rev, units, r['m'][me], r['m'][1 - me])
    return out


bn, bf, cn, cf, opp = sys.argv[1:6]
b = load(bf, bn, opp); p = load(cf, cn, opp)
keys = [k for k in p if k in b]; n = len(keys)
print('games', n)
for it in CASH:
    dm = sum(p[k][0][0][it] - b[k][0][0][it] for k in keys) / n; dr = sum(p[k][0][1][it] - b[k][0][1][it] for k in keys) / n
    du = sum(p[k][1][0][it] - b[k][1][0][it] for k in keys) / n
    print(f"{it:11s} d_own {dm:+7.0f} (units {du:+5.1f})  d_rival {dr:+7.0f}  d_margin {dm - dr:+7.0f}")
print('money d_own %+.0f d_rival %+.0f' % (sum(p[k][2] - b[k][2] for k in keys) / n, sum(p[k][3] - b[k][3] for k in keys) / n))
