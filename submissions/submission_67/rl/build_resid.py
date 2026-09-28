"""Build v2f + a trained market-gate residual (rl/ppo.py checkpoint) as a single-file agent.

    python submissions/submission_67/rl/build_resid.py NAME CKPT [zero=0]

Writes build/NAME/main.py (gauntlet name s67_NAME): tools/build.py's v2f (model v2, style 14, mask 1, calibrated TAU)
with the market gate replaced by fire_k = b_k + r_k > 0, deterministic. zero=1 builds the residual as 0 (must play
exactly as v2f; a parity check of the patch). Residual weights are embedded as float32.
"""
import ast, base64, io, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)

AGENT_OLD = "            cls = np.where(1 - pr[:, 0] > np.array(TAU), 1 + pr[:, 1:].argmax(1), 0)"
AGENT_NEW = "            cls = np.where(_resid_fire(ml, _NET.zm), 1 + pr[:, 1:].argmax(1), 0)"
NET_OLD = "        zm = np.concatenate([pooled, h.max((1, 2)), gp])\n"
NET_NEW = NET_OLD + "        self.zm = zm\n"

RESID_FN = '''

_LTAU = np.log(np.array(TAU, np.float64)) - np.log1p(-np.array(TAU, np.float64))


def _lse(x, axis):
    m = x.max(axis, keepdims=True)
    return (m + np.log(np.exp(x - m).sum(axis, keepdims=True))).squeeze(axis)


def _resid_fire(ml, zm):
    """market gate of rl/ppo.py: fire iff logit(P(count>0)) - logit(TAU) + residual > 0"""
    ml = ml.astype(np.float64)
    lse = _lse(ml, 1)
    b = (_lse(ml[:, 1:], 1) - lse) - (ml[:, 0] - lse) - _LTAU
    if RESID is None:
        return b > 0
    x = np.concatenate([np.asarray(zm, np.float64), np.clip(b, -10, 10) / 5])
    h = np.maximum(RESID['0.weight'] @ x + RESID['0.bias'], 0)
    h = np.maximum(RESID['2.weight'] @ h + RESID['2.bias'], 0)
    r = RESID_R * np.tanh((RESID['4.weight'] @ h + RESID['4.bias']) / RESID_R)
    return b + r > 0
'''


def main():
    name, ckpt = sys.argv[1], sys.argv[2]
    zero = len(sys.argv) > 3 and sys.argv[3] == '1'
    import torch
    ck = torch.load(ckpt, map_location='cpu')
    base = open(os.path.join(S67, 'build', 'v2f', 'main.py'), encoding='utf-8').read()
    lines = base.split('\n')
    i = [k for k, l in enumerate(lines) if l.startswith('_SRC = ')]
    assert len(i) == 1
    srcd = ast.literal_eval(lines[i[0]][len('_SRC = '):])
    assert srcd['net'].count(NET_OLD) == 1
    lines[i[0]] = '_SRC = {"feat": %r, "net": %r}' % (srcd['feat'], srcd['net'].replace(NET_OLD, NET_NEW))
    pre, agent = '\n'.join(lines).split('del _W\n', 1)
    assert agent.count(AGENT_OLD) == 1
    agent = agent.replace(AGENT_OLD, AGENT_NEW)
    tau = [l for l in agent.split('\n') if l.startswith('TAU = ')][0]
    tau = ast.literal_eval(tau[len('TAU = '):tau.index(']') + 1])
    assert abs(np.array(ck['cfg']['tau']) - np.array(tau)).max() < 1e-4, 'checkpoint trained against other thresholds'
    rb = io.BytesIO()
    np.savez_compressed(rb, **{k: v.numpy().astype(np.float32) for k, v in ck['pol'].items()})
    rb64 = base64.b64encode(rb.getvalue()).decode()
    pre = pre.replace('"""Sub 67 DSM behavioural clone: model v2', '"""Sub 67 DSM clone v2f + PPO market-gate residual %s%s; model v2'
                      % (os.path.basename(ckpt), ' (ZERO residual)' if zero else ''), 1)
    resid = ['del _W',
             '_R = _np.load(_io.BytesIO(_b64.b64decode("%s")))' % rb64,
             'RESID = None' if zero else 'RESID = {k: _R[k].astype(_np.float64) for k in _R.files}',
             'RESID_R = %r' % float(ck['cfg']['R_MAX']),
             'del _R', '']
    assert agent.count('\ndef agent(') == 1
    agent = agent.replace('\ndef agent(', RESID_FN + '\n\ndef agent(')    # gauntlets take the last callable: agent
    out = pre + '\n'.join(resid) + agent
    d = os.path.join(S67, 'build', name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(out)
    print('built', os.path.join(d, 'main.py'), '%.1f MB' % (len(out) / 1e6))


if __name__ == '__main__':
    main()
