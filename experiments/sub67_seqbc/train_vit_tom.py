"""vit_tom: the vit arm fine-tuned with DSM's tomato switch split into its own style.

DSM starts tomato in some games and not others (per submission). Pooled under one style, the clone learned to
continue tomato but never to start it. Here DSM seat-games with no BUY_SEED TOMATO before day 20 move to the free
slot 31; tomato games stay style 0, so a build playing STYLE 0 is the tomato DSM.

    python experiments/sub67_seqbc/train_vit_tom.py

Fast recipe: init from vit2.pt (runs2, copied into RUNS), DSM + styles 1-5 only, 2 epochs at lr/4. Progress: <RUNS>/local.log.
"""
import json
import os

import numpy as np

import run_local as R
import s67tx as X

NO_TOM = 31
X.ARMS['vit_tom'] = dict(X.ARMS['vit'], init='vit2', styles=[0, 1, 2, 3, 4, 5], epochs=2, lr=X.ARMS['vit']['lr'] / 4)


def restyle_map(root):
    k = X.F.MKI['BUY_SEED TOMATO']
    out = {}
    for line in open(os.path.join(root, 'index.jsonl')):
        m = json.loads(line)
        if not m['ok'] or m['style'] != 0:
            continue
        ml = np.load(os.path.join(root, '%d_%d.npz' % (m['ep'], m['seat'])))['mlab'][:480, k]
        if not (ml > 0).any():
            out[(m['ep'], m['seat'])] = NO_TOM
    return out


def main():
    import torch
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    root = os.path.join(R.S67, 'data4')
    rs = restyle_map(root)
    R.say('vit_tom: %d DSM seat-games moved to style %d (no tomato before d20)' % (len(rs), NO_TOM))
    c = X.ARMS['vit_tom']
    D = X.Data(root, dev='cuda', styles=set(c['styles']), threads=8, host_grid=True, restyle=rs)
    R.say('train vit_tom on', len(D.train_games), 'train games')
    bt = int(os.environ.get('VT_BATCH', '256'))     # 1024 pages the 12 GB home card (25x slower)
    r = X.train_arm(D, 'vit_tom', c, R.RUNS, batch_turns=bt, eval_turns=bt)
    R.say('trained vit_tom', json.dumps({k: round(v, 4) for k, v in r['final'].items()}))


if __name__ == '__main__':
    try:
        main()
        R.say('DONE vit_tom')
    except Exception:
        import traceback
        R.say('FAILED vit_tom', traceback.format_exc().replace('\n', ' | '))
        raise
