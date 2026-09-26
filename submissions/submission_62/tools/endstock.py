"""What each seat still holds at the final step (unsold stock + yield left on tiles), valued at final price."""
import glob, json, os, sys, collections
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clone_anatomy as C
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD = {'GOOSE': 'EGG', 'COW': 'MILK', 'SHEEP': 'WOOL'}


def one(path):
    d = json.load(open(path, encoding='utf-8')); st = d['steps']; names = d['info']['TeamNames']; s = names.index(C.ME)
    o = st[-1]
    out = dict(ep=int(os.path.basename(path).split('-')[1]), margin=d['rewards'][s] - d['rewards'][1 - s], opp=names[1 - s])
    px = o[0]['observation']['market']['prices']
    for tag, p in (('us', s), ('op', 1 - s)):
        ob = o[p]['observation']; pr = ob['private']
        held = collections.Counter(pr.get('shed', {}))
        for inv in pr.get('inventories', []):
            held.update(inv)
        tile = collections.Counter()
        for row in ob['farms'][p]['tiles']:
            for t in row:
                if isinstance(t, dict):
                    it = t.get('crop') if t.get('kind') == 'PLANT' else PROD.get(t.get('animal'))
                    if it and t.get('yield_units'):
                        tile[it] += t['yield_units']
                    if t.get('fertilizer_available'):
                        tile['FERTILIZER'] += t['fertilizer_available']
        out[tag] = dict(held={k: v for k, v in held.items() if v and k in px}, tile=dict(tile),
                        val_held=sum(v * px.get(k, 0) for k, v in held.items()), val_tile=sum(v * px.get(k, 0) for k, v in tile.items()))
    return out


if __name__ == '__main__':
    fs = sorted({os.path.basename(f): f for D in C.DIRS + [os.path.join(HERE, 'runs', 'eps')] for f in glob.glob(D + '/episode-*-replay.json')}.values())
    with ProcessPoolExecutor(8) as ex, open(os.path.join(HERE, 'runs', 'endstock.jsonl'), 'w') as fo:
        for r in ex.map(one, fs):
            fo.write(json.dumps(r) + '\n')
