"""Build reproducible sub30 ablations from the frozen submission 29."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def build(name='submission_30', opening=True, goose='legacy', sales='all', deposits='all', early=False, yarn_smoothie=None, pump90=False, reorder=False, adaptive_route=False):
    source = (ROOT/'submissions/submission_29/main.py').read_text(encoding='utf-8')
    # Keep the historical layer intact; change only checked, unique hooks.
    def replace(old, new):
        nonlocal source
        assert source.count(old) == 1, old[:100]
        source = source.replace(old, new)
    if opening:
        replace('resp=_OG_RESP.get(fp,[])', 'resp=[]  # sub30: reserve opening cash for the complete seed schedule')
    if goose == 'legacy':
        replace("_GOOSE_SHOPS = ('BAKERY', 'BRUNCH_SPOT')", "_GOOSE_SHOPS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'PET_CAFE', 'YARN_STORE')")
    elif goose == 'oneegg':
        replace("shops[0] in _GOOSE_SHOPS and shops[1] in _GOOSE_SHOPS", "any(s in _GOOSE_SHOPS for s in shops[:2])")
    replace("def _sub29_finish(obs, result, state):\n", "def _sub29_finish(obs, result, state):\n    accelerated = {}\n")
    replace("target_animal = None\n        if len(tape_cmd)", "target_animal = None\n        if tape_cmd[:2] == ['PLACE', 'COW'] and inv.get('GOOSE', 0) > 0 and _GOOSE_STATES.get(seat, {}).get('carrying', {}).get(actor, 0) > 0:\n            target_animal = 'GOOSE'\n        elif len(tape_cmd)")
    replace("pending = state['repairs'].get(actor)", "pending = state['repairs'].get(actor)\n        if pending and pending[0] == pos and pending[1] == 'GOOSE' and isinstance(tile, dict) and tile.get('animal') == 'GOOSE':\n            goose_state = _GOOSE_STATES.get(seat)\n            if goose_state is not None:\n                goose_state['sites'].add(pos)\n                goose_state['carrying'][actor] = max(0, goose_state['carrying'].get(actor, 0) - 1)\n            del state['repairs'][actor]\n            pending = None")
    replace("workers[actor] = ['PLACE', pending[1]]\n                del state['repairs'][actor]", "workers[actor] = ['PLACE', pending[1]]\n                if pending[1] != 'GOOSE':\n                    del state['repairs'][actor]")
    if deposits == 'all':
        replace("if is_noop_harvest or is_noop_pass:\n                for item in ('MILK', 'WOOL'):", "if _is_noop(command, tile, inv, private['seeds'], pos, 10):\n                for item in sorted(('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG', 'CARROT', 'TOMATO'), key=lambda k: -inv.get(k, 0) * obs['market']['prices'].get(k, 0)):")
    replace("workers[actor] = ['PLACE', item, qty]\n                        _SUB29_REPORT", "workers[actor] = ['PLACE', item, qty]\n                        accelerated[item] = accelerated.get(item, 0) + qty\n                        _SUB29_REPORT")
    if sales != 'all':
        replace("for item in ('MILK', 'WOOL'):\n        planned =", "for item in accelerated:\n        planned =")
        if sales == 'new':
            replace("avail = max(0, int(stock.get(item, 0)) - planned)", "avail = min(accelerated[item], max(0, int(stock.get(item, 0)) - planned))")
        elif sales == 'parent':
            replace("avail = max(0, int(stock.get(item, 0)) - planned)", "avail = 0")
    if early:
        replace("_KG_START=int(_kgos.environ.get('KG_START','288'))", "_KG_START=int(_kgos.environ.get('KG_START','144'))")
    if yarn_smoothie is not None:
        replace("('YARN_STORE', 'SMOOTHIE_SHOP'): 11", f"('YARN_STORE', 'SMOOTHIE_SHOP'): {int(yarn_smoothie)}")
    if adaptive_route:
        replace("state['day6']=True", "if tuple(shops[:2]) == ('YARN_STORE', 'SMOOTHIE_SHOP') and _r37_similarity(observation) >= 0.85:\n            state['route'] = 9\n        state['day6']=True")
    if pump90:
        replace("globals()['_PUMP_MAX'] = min(90, max(25, num_wheat_shops * 18))", "globals()['_PUMP_MAX'] = 90")
    source += '\n\n' + (HERE/'sub30_layer.py').read_text()
    if reorder:
        replace("result = _SUB30_PARENT(observation, configuration)", "result = _SUB30_PARENT(observation, configuration)\n    if int(observation['step']) >= 144:\n        result = _r37_reorder_sales(observation, result)")
    compile(source, name, 'exec')
    dest = ROOT/'submissions'/name
    dest.mkdir(exist_ok=True)
    (dest/'main.py').write_text(source, encoding='utf-8')
    shutil.copy2(ROOT/'submissions/submission_29/policy_cpp.txt',dest/'policy_cpp.txt')
    with (dest/'submission.tar.gz').open('wb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as compressed:
        with tarfile.open(fileobj=compressed,mode='w') as archive:
            for filename in ('main.py','policy_cpp.txt'):
                info=archive.gettarinfo(str(dest/filename),arcname=filename)
                info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
                with (dest/filename).open('rb') as content:archive.addfile(info,content)
    settings=dict(opening=opening,goose=goose,sales=sales,deposits=deposits,early=early,
                  yarn_smoothie=yarn_smoothie,pump90=pump90,reorder=reorder,adaptive_route=adaptive_route)
    manifest={'parent':'submission_29','settings':settings,'sha256':{p:hashlib.sha256((dest/p).read_bytes()).hexdigest() for p in ('main.py','policy_cpp.txt','submission.tar.gz')}}
    (dest/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
    return dest


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--name',default='submission_30')
    p.add_argument('--goose',choices=['legacy','oneegg','strict'],default='legacy')
    p.add_argument('--sales',choices=['new','parent','all'],default='all')
    p.add_argument('--deposits',choices=['all','milk'],default='all')
    p.add_argument('--original-opening',action='store_true')
    p.add_argument('--early',action='store_true')
    p.add_argument('--yarn-smoothie',type=int)
    p.add_argument('--pump90',action='store_true')
    p.add_argument('--reorder',action='store_true')
    p.add_argument('--adaptive-route',action='store_true')
    a=p.parse_args()
    print(build(a.name,not a.original_opening,a.goose,a.sales,a.deposits,a.early,a.yarn_smoothie,a.pump90,a.reorder,a.adaptive_route))
