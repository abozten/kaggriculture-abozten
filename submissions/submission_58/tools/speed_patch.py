"""Output-identical speedups appended to a built main.py (redefines existing names only, so the
module's last callable is still `agent`).

_v92_p_forecast and _hp_quantity scanned every event of every candidate episode on each call to
count those inside a 10-day window; this indexes each (constant) episode's events by step once and
bisects to the window. Counts, scores and sort order are unchanged.
"""
SPEED = r'''

import bisect as _s58_bisect
_S58_EVIDX = {}
def _v92_p_forecast(obs, st):
    step = int(obs["step"])
    shops = tuple(obs["town"]["unlocked_shops"][:2])
    cands = _v92_p_pair(shops)
    if _V92_EP is not None:
        cands = [c for c in cands if c[0] % 2 != _V92_EP % 2]
    seen = st["obs"]
    lo = step - 240
    scored = []
    recent = [(tt, i) for (tt, i) in seen if tt >= lo]
    for ep, ev in cands:
        ix = _S58_EVIDX.get(id(ev))
        if ix is None or ix[0] is not ev or len(ix[2]) != len(ev):
            ks = sorted(ev, key=lambda k: k[0])
            ix = _S58_EVIDX[id(ev)] = (ev, [k[0] for k in ks], ks)
        a = _s58_bisect.bisect_left(ix[1], lo)
        b = _s58_bisect.bisect_left(ix[1], step - 1)
        m = f = 0
        for (tt, i) in ix[2][a:b]:
            if (tt, i) in seen or (tt - 1, i) in seen or (tt + 1, i) in seen:
                m += 1
            else:
                f += 1
        miss = sum(1 for (tt, i) in recent if (tt, i) not in ev and (tt - 1, i) not in ev and (tt + 1, i) not in ev)
        scored.append((m - 0.5 * f - 0.5 * miss, ev))
    scored.sort(key=lambda x: -x[0])
    return [ev for _, ev in scored[:_V92_P_TOP]]

def _hp_quantity(ev,item,step,seen):
    immediate=sum(ev.get((step+d,item),0) for d in (1,2))
    if immediate>=_V92_P_K: return immediate
    extended=sum(ev.get((step+d,item),0) for d in range(1,_HP_WINDOW+1))
    if extended<_V92_P_K: return immediate
    ix = _S58_EVIDX.get(id(ev))
    if ix is None or ix[0] is not ev or len(ix[2]) != len(ev):
        ks = sorted(ev, key=lambda k: k[0])
        ix = _S58_EVIDX[id(ev)] = (ev, [k[0] for k in ks], ks)
    a = _s58_bisect.bisect_left(ix[1], step - 240)
    b = _s58_bisect.bisect_left(ix[1], step - 1)
    prior=[(t,i) for (t,i) in ix[2][a:b] if i==item and ev[(t,i)]>=2]
    hits=sum(any((t+d,i) in seen for d in (-1,0,1)) for t,i in prior)
    if hits>=3 and hits>=0.7*len(prior):
        _HP_STATS['extension_signals']+=1
        return extended
    _HP_STATS['rejected_signals']+=1
    return immediate
'''


def apply(src):
    for name in ('def _v92_p_forecast(', 'def _hp_quantity(', '_V92_P_K', '_HP_WINDOW', '_HP_STATS'):
        assert name in src, name
    assert src.count('def _v92_p_forecast(') == 1 and src.count('def _hp_quantity(') == 1
    return src + SPEED
