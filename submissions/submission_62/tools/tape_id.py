"""Identify which route tape each seat of an official game ran, per day.

    python submissions/submission_62/tools/tape_id.py    -> runs/tape_id.jsonl

A seat's unit ops (farmer + hands, op name + args) are compared per turn against every tape in
sub 58's _ROUTES; per day we record the set of tapes matching >= 90% of that day's turns.
Also writes runs/tape_div.json: first step at which each pair of tapes differs in unit ops.
"""
import contextlib, glob, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clone_anatomy as C
SRC = os.path.join(ROOT, 'submissions', 'submission_58', 'dist', 'main.py')
_R = None


def routes():
    global _R
    if _R is None:
        g = {'__name__': 'tapeid'}
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            exec(compile(open(SRC, encoding='utf-8').read(), SRC, 'exec'), g)
        _R = {k: [units(a) for a in v] for k, v in g['_ROUTES'].items()}
    return _R


def units(a):
    if not isinstance(a, dict):
        return ()
    return tuple(tuple(u) if u else () for u in [a.get('farmer')] + list(a.get('hands') or []))


def match(seq, tape, t):
    a, b = seq[t], tape[t] if t < len(tape) else ()
    if not a and not b:
        return True
    # hands may be realigned by the executor: compare the multiset of ops
    return sorted(a) == sorted(b)


def one(path):
    R = routes()
    d = json.load(open(path, encoding='utf-8')); st = d['steps']; names = d['info']['TeamNames']; s = names.index(C.ME)
    out = dict(ep=int(os.path.basename(path).split('-')[1]), opp=names[1 - s], margin=d['rewards'][s] - d['rewards'][1 - s])
    for tag, p in (('us', s), ('op', 1 - s)):
        seq = [units(st[t][p].get('action')) for t in range(len(st))]
        # action at kaggle step t is applied to observation step t-1 -> tape index t-1
        seq = seq[1:] + [()]
        days = []
        for day in range(30):
            ts = range(24 * day, min(24 * day + 24, 719))
            best = {}
            for k, tape in R.items():
                m = sum(match(seq, tape, t) for t in ts)
                best[k] = m
            days.append({str(k): v for k, v in best.items()})
        out[tag] = days
    return out


def divergence():
    R = routes(); ks = sorted(R)
    div = {}
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            s = next((t for t in range(min(len(R[a]), len(R[b]))) if sorted(R[a][t]) != sorted(R[b][t])), 719)
            div['%d|%d' % (a, b)] = s
    return div


if __name__ == '__main__':
    json.dump(divergence(), open(os.path.join(HERE, 'runs', 'tape_div.json'), 'w'))
    fs = sorted({os.path.basename(f): f for D in C.DIRS + [os.path.join(HERE, 'runs', 'eps')] for f in glob.glob(D + '/episode-*-replay.json')}.values())
    with ProcessPoolExecutor(8) as ex, open(os.path.join(HERE, 'runs', 'tape_id.jsonl'), 'w') as fo:
        for r in ex.map(one, fs):
            fo.write(json.dumps(r) + '\n'); fo.flush()
    print('done')
