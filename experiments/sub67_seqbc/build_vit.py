"""Single-file Kaggle agent from a s67tx 'vit'-type arm (.pt): feat.py + vitnet.py (as module 'net') + src/agent.py.

    python experiments/sub67_seqbc/build_vit.py NAME PATH/TO/ARM.pt [STYLE=0]

Writes submissions/submission_67/build/NAME/main.py (float16 weights, base64), same layout as tools/build.py
(feature layout 184: EXTRA 1, N_STYLE 32). TAU = the arm's calibrated per-key thresholds.
"""
import base64
import io
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.join(HERE, '..', '..', 'submissions', 'submission_67')


def main():
    name, pt = sys.argv[1], sys.argv[2]
    style = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    blob = torch.load(pt, map_location='cpu', weights_only=False)
    c = blob['cfg']
    assert c['trunk'] == 'vit' and c['temporal'] == 'none' and not c['prev'], 'stateless vit arms only: %s' % c
    assert blob['ng'] == 184, blob['ng']
    W = {k: v.float().numpy() for k, v in blob['net'].items()}
    W['heads'] = np.array(c['heads'])
    buf = io.BytesIO()
    np.savez_compressed(buf, **{k: v.astype(np.float16) for k, v in W.items()})
    b64 = base64.b64encode(buf.getvalue()).decode()
    rd = lambda p: open(p, encoding='utf-8').read()  # noqa: E731
    feat = (rd(os.path.join(S67, 'src', 'feat.py')).replace('EXTRA = 1 ', 'EXTRA = 1 ').replace('N_STYLE = 32 ', 'N_STYLE = 32 ')
            .replace("OPP_DETAIL = int(__import__('os').environ.get('S67_OPP_DETAIL', '0'))", 'OPP_DETAIL = 0'))
    net = rd(os.path.join(HERE, 'vitnet.py'))
    agent = (rd(os.path.join(S67, 'src', 'agent.py')).replace('STYLE = 14\n', 'STYLE = %d\n' % style)
             .replace('MASK = 1\n', 'MASK = 1\n').replace('TAU = None ', 'TAU = %r ' % [round(t, 4) for t in blob['tau']]))
    assert 'TAU = [' in agent and 'STYLE = %d\n' % style in agent
    out = ['"""Sub 67 BC clone, ViT trunk: arm %s, style %d (built by experiments/sub67_seqbc/build_vit.py)."""' % (
               os.path.basename(pt)[:-3], style),
           'import base64 as _b64, io as _io, sys as _sys, types as _types',
           'import numpy as _np',
           '_SRC = {"feat": %r, "net": %r}' % (feat, net),
           'for _n in ("feat", "net"):',
           '    _m = _types.ModuleType(_n)',
           '    _sys.modules[_n] = _m',
           '    exec(compile(_SRC[_n], _n + ".py", "exec"), _m.__dict__)',
           '_W = _np.load(_io.BytesIO(_b64.b64decode("%s")))' % b64,
           'WEIGHTS = {k: _W[k].astype(_np.float32) for k in _W.files}',
           'del _W',
           agent]
    d = os.path.join(S67, 'build', name)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'main.py')
    open(p, 'w', encoding='utf-8').write('\n'.join(out))
    print('built', os.path.abspath(p), '%.1f MB' % (os.path.getsize(p) / 1e6))


if __name__ == '__main__':
    main()
