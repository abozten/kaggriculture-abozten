"""Per-episode sale anatomy of sub 58's official games: product revenue gap us - rival.

    python submissions/submission_60/tools/loss_anatomy.py > submissions/submission_60/runs/anatomy.jsonl
"""
import glob, json, os, sys, contextlib, io
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_51', 'tools'))
REP = os.path.join(ROOT, 'submissions', 'submission_58', 'runs', 'official_replays')


def one(f):
    from anatomy import seat, market_cash
    d = json.load(open(f))
    s = d['info']['TeamNames'].index('abozten')
    mc, _ = market_cash(d['steps'])
    out = dict(ep=int(os.path.basename(f).split('-')[1]), seed=d['info']['seed'], seat=s,
               opp=d['info']['TeamNames'][1 - s], margin=d['rewards'][s] - d['rewards'][1 - s],
               shops=d['steps'][-1][0]['observation']['town']['unlocked_shops'])
    for tag, p in (('us', s), ('op', 1 - s)):
        a = seat(d['steps'], p)
        out[tag] = dict(cash={k: round(sum(v[1])) for k, v in mc[p].items()},
                        units={k: sum(v[0]) for k, v in mc[p].items()},
                        placed={k: len(v) for k, v in a['placed'].items()},
                        planted={k: sum(v) for k, v in a['planted'].items()},
                        quad=a['quad_day'], hires=a['hires_by_day'],
                        money=[round(x) for x in a['money_by_day']])
    return out


if __name__ == '__main__':
    fs = sorted(glob.glob(REP + '/episode-*-replay.json'))
    with ProcessPoolExecutor(10) as ex:
        for r in ex.map(one, fs):
            print(json.dumps(r), flush=True)
