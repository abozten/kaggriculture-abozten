"""Build a single-file Kaggle agent from src/ + models/MODEL.npz.

    python submissions/submission_67/tools/build.py NAME MODEL [STYLE=14] [MASK=1] [TAU=1] [COORD=0] [FERT_COORD=0]

Writes build/NAME/main.py (registered in the gauntlet as s67_NAME). Weights are embedded as float16 npz, base64.
"""
import base64, io, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)


def main():
    name, model = sys.argv[1], sys.argv[2]
    style = int(sys.argv[3]) if len(sys.argv) > 3 else 14
    mask = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    tau = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    coord = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    fert_coord = int(sys.argv[7]) if len(sys.argv) > 7 else 0
    W = np.load(os.path.join(S67, 'models', model + '.npz'))
    buf = io.BytesIO()
    np.savez_compressed(buf, **{k: W[k].astype(np.float16) for k in W.files})
    b64 = base64.b64encode(buf.getvalue()).decode()
    extra, nstyle, opp_detail = {144: (0, 16, 0), 168: (1, 16, 0), 184: (1, 32, 0),
                                 195: (1, 16, 1)}[W['gproj.weight'].shape[1]]   # feature layout by model version
    src = lambda f: (open(os.path.join(S67, 'src', f), encoding='utf-8').read().replace('EXTRA = 1 ', 'EXTRA = %d ' % extra)
                     .replace('N_STYLE = 32 ', 'N_STYLE = %d ' % nstyle)
                     .replace("OPP_DETAIL = int(__import__('os').environ.get('S67_OPP_DETAIL', '0'))",
                              'OPP_DETAIL = %d' % opp_detail))
    agent = (src('agent.py').replace('STYLE = 14\n', 'STYLE = %d\n' % style).replace('MASK = 1\n', 'MASK = %d\n' % mask)
             .replace('COORD = 0 ', 'COORD = %d ' % coord).replace('FERT_COORD = 0 ', 'FERT_COORD = %d ' % fert_coord))
    cal = os.path.join(S67, 'models', os.environ.get('S67_TAU_MODEL', model) + '.json')
    if tau and os.path.exists(cal):
        agent = agent.replace('TAU = None ', 'TAU = %r ' % [round(t, 4) for t in json.load(open(cal))['tau']])
    out = ['"""Sub 67 DSM behavioural clone: model %s, style %d, mask %d (built by tools/build.py)."""' % (model, style, mask),
           'import base64 as _b64, io as _io, sys as _sys, types as _types',
           'import numpy as _np',
           '_SRC = {"feat": %r, "net": %r}' % (src('feat.py'), src('net.py')),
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
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write('\n'.join(out))
    print('built', os.path.join(d, 'main.py'), '%.1f MB' % (os.path.getsize(os.path.join(d, 'main.py')) / 1e6))


if __name__ == '__main__':
    main()
