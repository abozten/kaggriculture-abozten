#!/usr/bin/env python3
"""Pool every route tape from our build and the public agents; dedupe by content from step 144 on.

    python submissions/submission_58/tools/tape_pool.py OUT.json

For each distinct post-split tape: which agents carry it (and under which route id), its
day 6-10 animal buys, land buys, tomato/strawberry/carrot plants, hires, and the shop pairs that
each agent's own table sends to it.
"""
import collections, contextlib, hashlib, io, json, os, sys, traceback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
SOURCES = {'sub54': 'submissions/submission_54/dist/main.py'}
for d in sorted(os.listdir(os.path.join(ROOT, 'other_people'))):
    for f in ('main.py', 'base_agent.py'):
        p = os.path.join('other_people', d, f)
        if os.path.exists(os.path.join(ROOT, p)) and os.path.getsize(os.path.join(ROOT, p)) > 100000:
            SOURCES[d] = p
            break
SHOPS8 = ['BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PET_CAFE', 'PIZZA_SHOP', 'SMOOTHIE_SHOP', 'YARN_STORE']


def load(path):
    g = {'__name__': 'pool'}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        exec(compile(open(os.path.join(ROOT, path), encoding='utf-8').read(), path, 'exec'), g)
    return g


def summary(tape):
    buys = collections.Counter(); plants = collections.Counter(); land = []; hires = 0
    for t, a in enumerate(tape):
        if not isinstance(a, dict):
            continue
        for o in a.get('market') or []:
            if not o:
                continue
            if o[0] == 'BUY_ANIMAL' and 144 <= t < 264:
                buys[o[1][:2]] += o[2]
            elif o[0] == 'BUY_LAND':
                land.append('d%dh%d' % (t // 24, t % 24))
            elif o[0] == 'HIRE':
                hires += 1
        for u in [a.get('farmer')] + list(a.get('hands') or []):
            if u and u[0] == 'PLANT' and len(u) > 1:
                plants[u[1][:2]] += 1
    return dict(animals=dict(buys), land=land, plants=dict(plants), hires=hires)


def fp(tape, start=144):
    return hashlib.sha1(json.dumps(tape[start:], sort_keys=True).encode()).hexdigest()[:12]


if __name__ == '__main__':
    out = sys.argv[1]
    pool = {}
    agents = {}
    for name, path in SOURCES.items():
        try:
            g = load(path)
        except Exception:
            print(name, 'LOAD FAIL', traceback.format_exc()[-300:]); continue
        R = g.get('_ROUTES')
        if not R:
            print(name, 'no _ROUTES'); continue
        router = g.get('_router')
        # which route does this agent's own table pick for each shop pair (rival key unknown -> None)
        table = {}
        if router:
            for a in SHOPS8:
                for b in SHOPS8:
                    st = {'rkey': None}
                    obs = {'town': {'unlocked_shops': [a, b]}, 'farms': [{}, {}], 'player': 0, 'market': {'inventory': {}}}
                    try:
                        table[a + '|' + b] = router(obs, 144, st)
                    except Exception as e:
                        table[a + '|' + b] = 'ERR'
        agents[name] = dict(path=path, n_routes=len(R), table=table)
        for rid, tape in R.items():
            k = fp(tape)
            e = pool.setdefault(k, dict(fp=k, carriers=[], prefix=fp(tape[:144], 0), len=len(tape), **summary(tape)))
            e['carriers'].append('%s:%s' % (name, rid))
            e.setdefault('pairs', {}).setdefault(name, [])
            e['pairs'][name] += [p for p, r in table.items() if r == rid]
        print('%-18s routes %3d  distinct so far %d' % (name, len(R), len(pool)), flush=True)
    json.dump(dict(agents=agents, pool=pool), open(out, 'w'), indent=1)
    ours = {k for k, e in pool.items() if any(c.startswith('sub54:') for c in e['carriers'])}
    print('\nours', len(ours), 'foreign-only', len(pool) - len(ours))
    for k, e in sorted(pool.items(), key=lambda kv: -len(kv[1]['carriers'])):
        if k in ours:
            continue
        used = {a: len(v) for a, v in e['pairs'].items() if v}
        print(k, 'prefix', e['prefix'], 'animals', e['animals'], 'land', e['land'], 'plants', e['plants'], 'hires', e['hires'],
              'carriers', e['carriers'][:6], '...' if len(e['carriers']) > 6 else '', 'used', used)
