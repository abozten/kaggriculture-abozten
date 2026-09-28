"""Index a submission's ladder episodes: opponent, margin, money, shops (replays kept for losses).

    python submissions/submission_52/tools/pull_ladder.py SUBMISSION_REF OUT_DIR
"""
import os, sys, subprocess, concurrent.futures, json, pathlib
sys.stdout.reconfigure(encoding='utf-8')
ref, out = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
    env[k] = ''
p = subprocess.run(['kaggle', 'competitions', 'episodes', ref, '-v'], capture_output=True, text=True, env=env, check=True)
ids = [int(s.split(',')[0]) for s in p.stdout.splitlines()[1:] if s and s[0].isdigit() and 'COMPLETED' in s]
idx_path = out / 'index.json'
existing = {r['ep']: r for r in json.load(open(idx_path, encoding='utf-8'))} if idx_path.exists() else {}


def get(ep):
    if ep in existing and 'error' not in existing[ep]:
        return existing[ep]
    f = out / f'episode-{ep}-replay.json'
    if not f.exists():
        q = subprocess.run(['kaggle', 'competitions', 'replay', str(ep), '-p', str(out)], capture_output=True, text=True, env=env)
        if q.returncode:
            return dict(ep=ep, error=q.stderr[-300:])
    try:
        d = json.load(open(f, encoding='utf-8'))
        s = d['info']['TeamNames'].index('abozten'); o = 1 - s
        r = dict(ep=ep, seed=d['info'].get('seed'), seat=s, opponent=d['info']['TeamNames'][o],
                 margin=d['rewards'][s] - d['rewards'][o], money=d['rewards'][s], opponent_money=d['rewards'][o],
                 shops=d['steps'][-1][0]['observation']['town']['unlocked_shops'], status=d['statuses'])
        return r
    except Exception as e:
        return dict(ep=ep, error=repr(e))


rows = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    for r in pool.map(get, ids):
        rows[r['ep']] = r
json.dump(list(rows.values()), open(idx_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
ok = [r for r in rows.values() if 'margin' in r]
print('episodes', len(ids), 'ok', len(ok), 'wins', sum(r['margin'] > 0 for r in ok), 'errors', len(rows) - len(ok))
