"""Sale-timing efficiency per seat: fill price vs that day's max quote, hour-0 share, lot size.

    python submissions/submission_62/tools/timing.py   (needs runs/anat.jsonl + replays for quotes)
"""
import collections, glob, json, os, statistics as S, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clone_anatomy as C
PREM = ('STRAWBERRY', 'MELON', 'CARROT', 'TOMATO', 'EGG', 'MILK', 'WOOL')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def quotes(path):
    d = json.load(open(path, encoding='utf-8'))
    return [s[0]['observation']['market']['prices'] for s in d['steps']]


def one(args):
    path, r = args
    q = quotes(path)
    out = {}
    for tag, p in (('us', r['us_p']), ('op', r['op_p'])):
        o = {}
        for it in PREM:
            u = cash = dmax = h0 = lots = 0
            for e in r['ev']:
                if e[1] == p and e[3] == 'SELL' and e[4] == it:
                    t = e[0]; day = (t - 1) // 24
                    mx = max(q[k][it] for k in range(24 * day, min(24 * day + 24, len(q))))
                    u += e[5]; cash += e[6]; dmax += e[5] * mx; lots += 1
                    h0 += e[5] if (t - 1) % 24 in (0, 23) else 0
            o[it] = (u, cash, dmax, h0, lots)
        out[tag] = o
    return dict(ep=r['ep'], margin=r['margin'], clone=r['clone'], opp=r['opp'], t=out)


if __name__ == '__main__':
    paths = {int(os.path.basename(f).split('-')[1]): f for D in C.DIRS + [os.path.join(HERE, 'runs', 'eps')]
             for f in glob.glob(D + '/episode-*-replay.json')}
    rows = [json.loads(l) for l in open(os.path.join(HERE, 'runs', 'anat.jsonl'), encoding='utf-8')]
    extra = os.path.join(HERE, 'runs', 'eps', 'ep113769898.json')
    if os.path.exists(extra):
        rows.append(json.load(open(extra)))
    for r in rows:
        r['clone'] = max(r['dist'][:6]) <= 1
    with ProcessPoolExecutor(8) as ex, open(os.path.join(HERE, 'runs', 'timing.jsonl'), 'w') as fo:
        for x in ex.map(one, [(paths[r['ep']], r) for r in rows]):
            fo.write(json.dumps(x) + '\n')
    print('done')
