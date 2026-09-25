#!/usr/bin/env python3
"""Field scan: stream ladder replays, identify both seats against the public agents, keep a compact record.

    python tools/fieldscan.py EPISODES.txt OUT.jsonl [workers]

EPISODES.txt: one episode id per line. Per episode: download the replay (kaggle API) into runs/raw/,
re-feed each seat's observations to every candidate (longest exact action prefix, as in the sub 53 ladder
audit), write one compact row, delete the raw replay. The compact row keeps what later analyses need
without the 32 MB file: seed, team names, final money, per-seat hourly money, per-seat action list,
and the hourly market prices/inventories. Resumable: episodes already in OUT.jsonl are skipped.
"""
import contextlib, copy, io, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RAW = Path(__file__).resolve().parents[1] / 'runs' / 'raw'
OP = REPO / 'other_people'
CANDS = {'cha22': OP / 'cha22/main.py', 'herd_safe': OP / 'herd_safe_v3/main.py', 'pop_robust': OP / 'pop_robust/main.py',
         'pipe16': OP / 'pipe16/main.py', 'v57': OP / 'v57/main.py', 'v54': OP / 'v54/main.py', 'v50': OP / 'v50/main.py',
         'v47': OP / 'v47/main.py', 'harvest_ledger': OP / 'harvest_ledger/main.py', 'shepherds': OP / 'shepherds/main.py',
         'evgen': OP / 'evgen/main.py', 'fsv2': OP / 'farming_score_v2/main.py', 'v9_4': OP / 'v9_4/main.py',
         'ahmetberat': OP / 'ahmetberat/main.py', 'wonderful': OP / 'a_wonderful_life_main.py', 'hybrid59': OP / 'hybrid59/main.py',
         'sub50': REPO / 'submissions/submission_50/dist/main.py', 'sub39': REPO / 'submissions/submission_39/main.py'}
EXTRA = {}   # name -> path, filled from argv --cand name=path
sys.path.insert(0, str(REPO / 'submissions/submission_51/tools'))
import anatomy as ANAT   # exact per-unit market re-pricing + per-seat farm anatomy
_AGENTS = {}


def load(name, p):
    from kaggle_environments.agent import get_last_callable
    d = str(Path(p).parent)
    if d not in sys.path:
        sys.path.insert(0, d)
    for m in ('base_agent', 'shop_overlay', 'shop_predictor'):
        sys.modules.pop(m, None)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return get_last_callable(open(p, encoding='utf-8').read(), path=str(p))


def prefix(name, p, st, seat, cfg):
    ag = load(name, p)   # fresh agent per seat: agents keep module state
    n = 0
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        for t in range(len(st) - 1):
            obs = copy.deepcopy(st[t][seat]['observation']); obs.setdefault('step', t)
            a = ag(obs, cfg)
            if json.loads(json.dumps(a)) != st[t + 1][seat].get('action'):
                break
            n += 1
    return n


def process(ep):
    f = RAW / ('episode-%d-replay.json' % ep)
    try:
        d = json.load(open(f, encoding='utf-8'))
        st = d['steps']; cfg = d.get('configuration', {})
        names = d['info'].get('TeamNames')
        seats = []
        for s in (0, 1):
            m = {}
            for name, p in {**CANDS, **EXTRA}.items():
                try:
                    m[name] = prefix(name, p, st, s, cfg)
                except Exception:
                    m[name] = -1
            best = max(m, key=m.get)
            seats.append(dict(name=names[s], best=best, n=m[best], match={k: v for k, v in m.items() if v >= 25}))
        o0 = [st[t][0]['observation'] for t in range(len(st))]
        anat = []
        try:
            mc, stats = ANAT.market_cash(st)
            for s in (0, 1):
                a = ANAT.seat(st, s)
                a.pop('money_by_day', None)
                a['cash'] = {k: [sum(v[0]), sum(v[1])] for k, v in mc[s].items()}
                a['cash_day'] = {k: v[1] for k, v in mc[s].items()}
                anat.append(a)
            anat.append(dict(check=stats))
        except Exception as e:
            anat = [dict(error=repr(e))]
        row = dict(anat=anat,ep=ep, seed=d['info'].get('seed'), names=names, steps=len(st),
                   money=[o0[-1]['farms'][i]['money'] for i in (0, 1)],
                   status=[st[-1][i]['status'] for i in (0, 1)],
                   shops=o0[-1].get('town', {}).get('unlocked_shops', []),
                   quads=[o0[-1]['farms'][i]['unlocked_quadrants'] for i in (0, 1)],
                   hourly_money=[[o0[t]['farms'][i]['money'] for t in range(0, len(st), 24)] for i in (0, 1)],
                   prices=[o0[t]['market']['prices'] for t in range(0, len(st), 6)],
                   actions=[[st[t][i].get('action') for t in range(1, len(st))] for i in (0, 1)],
                   seats=seats)
        return row
    except Exception as e:
        return dict(ep=ep, error=repr(e))
    finally:
        try:
            f.unlink()
        except Exception:
            pass


def download(api, ep):
    for k in range(6):
        try:
            api.competition_episode_replay(ep, path=str(RAW), quiet=True)
            return True
        except Exception as e:
            print('dl err', ep, repr(e)[:120], flush=True)
            time.sleep(10 * (k + 1))
    return False


def main():
    global EXTRA
    args = [a for a in sys.argv[1:] if not a.startswith('--cand')]
    for a in sys.argv[1:]:
        if a.startswith('--cand'):
            k, v = a.split('=', 1)[1].split(':', 1); EXTRA[k] = v
    eps = [int(x) for x in open(args[0]).read().split()]
    out = Path(args[1]); workers = int(args[2]) if len(args) > 2 else 8
    done = set()
    if out.exists():
        done = {json.loads(l)['ep'] for l in out.open(encoding='utf-8')}
    eps = [e for e in eps if e not in done]
    RAW.mkdir(parents=True, exist_ok=True)
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi(); api.authenticate()
    print('todo', len(eps), flush=True)
    with ProcessPoolExecutor(workers) as ex, out.open('a', encoding='utf-8') as fo:
        pend = []
        for i, ep in enumerate(eps):
            if download(api, ep):
                pend.append(ex.submit(process, ep))
            # keep at most 2*workers replays on disk
            while len(pend) >= 2 * workers or (i == len(eps) - 1 and pend):
                fut = pend.pop(0); r = fut.result()
                fo.write(json.dumps(r, ensure_ascii=False) + '\n'); fo.flush()
                s = r.get('seats') or [{}, {}]
                print('ep', r['ep'], r.get('error', ''), [(x.get('name', '?')[:14], x.get('best'), x.get('n')) for x in s], flush=True)
    print('done', flush=True)


if __name__ == '__main__':
    main()
