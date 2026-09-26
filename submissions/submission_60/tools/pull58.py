"""Download every sub 58 official episode not already stored locally (keeps wins too)."""
import os, subprocess, concurrent.futures, pathlib
root = pathlib.Path('submissions/submission_60/runs/official58').resolve()
have = {p.name for p in pathlib.Path('submissions/submission_58/runs/official_replays').glob('*.json')}
env = os.environ.copy()
for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
    env[k] = ''
p = subprocess.run(['kaggle', 'competitions', 'episodes', '56560762', '-v'], capture_output=True, text=True, env=env, check=True)
ids = [s.split(',')[0] for s in p.stdout.splitlines() if s.startswith('113') and 'COMPLETED' in s]
todo = [e for e in ids if f'episode-{e}-replay.json' not in have and not (root / f'episode-{e}-replay.json').exists()]
print('episodes', len(ids), 'todo', len(todo), flush=True)
def get(e):
    r = subprocess.run(['kaggle', 'competitions', 'replay', e, '-p', str(root)], capture_output=True, text=True, env=env)
    return e, r.returncode, r.stderr[-200:]
with concurrent.futures.ThreadPoolExecutor(5) as ex:
    for i, (e, rc, err) in enumerate(ex.map(get, todo), 1):
        if rc or i % 10 == 0:
            print(i, e, rc, err, flush=True)
print('done', flush=True)
