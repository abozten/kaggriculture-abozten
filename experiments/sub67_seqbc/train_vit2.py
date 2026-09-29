"""vit retrained on the refreshed data4 (7,597 seat-games), then a gauntlet vs v4df / v2f / v4f.

    python experiments/sub67_seqbc/train_vit2.py [train|gauntlet|all]

Same config as the Colab 'vit' arm; grid kept in host RAM (host_grid) so the 12 GB card doesn't page. Resumable.
"""
import json
import os
import sys

import run_local as R
import s67tx as X

X.ARMS['vit2'] = dict(X.ARMS['vit'])


def train():
    import torch
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    if os.path.exists(os.path.join(R.RUNS, 'vit2.json')):
        return
    D = X.Data(os.path.join(R.S67, 'data4'), dev='cuda', threads=8, host_grid=True)
    R.say('train vit2 on', len(D.train_games), 'train games')
    r = X.train_arm(D, 'vit2', X.ARMS['vit2'], R.RUNS, batch_turns=1024, eval_turns=1024)
    R.say('trained vit2', json.dumps({k: round(v, 4) for k, v in r['final'].items()}))


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    try:
        if what in ('train', 'all'):
            train()
        if what in ('gauntlet', 'all'):
            R.GAUNTLET_ARMS = ['vit2']
            R.gauntlet()
        R.say('DONE vit2', what)
    except Exception:
        import traceback
        R.say('FAILED vit2', traceback.format_exc().replace('\n', ' | '))
        raise
