"""Rival farm features visible to our agent at step 144 (day 6), per bench world.

    python tools/rival_feats.py WORLDS.json OUT.json
"""
import json, os, sys, collections
from concurrent.futures import ProcessPoolExecutor
KEYS = ['WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'GOOSE', 'COW', 'SHEEP', 'COOP', 'PASTURE', 'quads', 'money', 'hands']


def feats(obs, rival):
    f = obs['farms'][rival]
    c = collections.Counter()
    for row in f['tiles']:
        for t in row:
            if isinstance(t, dict):
                k = t.get('kind')
                if k == 'PLANT':
                    c[t['crop']] += 1
                elif k in ('COOP', 'PASTURE'):
                    c[t.get('animal') or k] += 1
    c['quads'] = len(f['unlocked_quadrants'])
    c['money'] = f['money']
    c['hands'] = f.get('hires_today', 0)
    return {k: c.get(k, 0) for k in KEYS}


def one(w):
    path, us = w
    d = json.load(open(path, encoding='utf-8'))
    o = d['steps'][144][0]['observation']
    return '%s:%d' % (os.path.basename(path), us), dict(feats(o, 1 - us), shops=o['town']['unlocked_shops'][:2],
                                                        rival=d['info']['TeamNames'][1 - us])


if __name__ == '__main__':
    W = json.load(open(sys.argv[1]))
    with ProcessPoolExecutor(2) as ex:
        out = dict(ex.map(one, W))
    json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    print(len(out))
