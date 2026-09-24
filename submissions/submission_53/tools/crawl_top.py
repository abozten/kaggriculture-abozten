"""Find the leaderboard top teams' submissions by crawling episode agent lists, then
download a sample of their replays.

    python tools/crawl_top.py OUT_DIR [top_n=12] [max_calls=300] [per_team=12]

Episodes list both agents' submission ids, so BFS from our own submissions reaches
opponents' submissions; the newest submission seen per top team is kept.
Writes OUT_DIR/manifest.json: {team: {submission, episodes: [...]}}.
"""
import collections, json, os, subprocess, sys, time
from kaggle.api.kaggle_api_extended import KaggleApi

OUT = sys.argv[1]
TOP_N = int(sys.argv[2]) if len(sys.argv) > 2 else 12
MAX_CALLS = int(sys.argv[3]) if len(sys.argv) > 3 else 300
PER_TEAM = int(sys.argv[4]) if len(sys.argv) > 4 else 12
os.makedirs(OUT, exist_ok=True)
api = KaggleApi(); api.authenticate()

top = [(x.team_name, x.team_id) for x in api.competition_leaderboard_view('kaggriculture')[:TOP_N]]
top_ids = {tid for _, tid in top}
print('top teams:', [t for t, _ in top], flush=True)

mine = [int(s.ref) for s in api.competition_submissions('kaggriculture')][:12]
queue = collections.deque(mine)
seen = set(queue)
subs_by_team = collections.defaultdict(set)   # team_id -> submission ids seen
episodes_by_sub = {}
calls = 0
while queue and calls < MAX_CALLS:
    sid = queue.popleft()
    try:
        eps = api.competition_list_episodes(sid)
    except Exception as e:
        print('fail', sid, e, flush=True); continue
    calls += 1
    episodes_by_sub[sid] = [(e.id, [(a.submission_id, a.team_id, a.team_name, a.reward) for a in e.agents]) for e in eps]
    front = []
    for e in eps:
        for a in e.agents:
            subs_by_team[a.team_id].add(a.submission_id)
            if a.submission_id not in seen:
                seen.add(a.submission_id)
                (front.append if a.team_id in top_ids else queue.append)(a.submission_id)
    for s in front:  # top-team submissions first
        queue.appendleft(s)
    found = [t for t, tid in top if any(s in episodes_by_sub for s in subs_by_team[tid])]
    if calls % 10 == 0:
        print(f'calls {calls} queue {len(queue)} top teams listed {len(found)}/{len(top)}', flush=True)
    if len(found) >= len(top) - 1 and calls >= 40:
        break

manifest = {}
for name, tid in top:
    listed = [s for s in subs_by_team[tid] if s in episodes_by_sub]
    if not listed:
        continue
    sid = max(listed)  # newest submission
    eps = [e for e in episodes_by_sub[sid]]
    manifest[name] = {'team_id': tid, 'submission': sid, 'n_episodes': len(eps),
                      'episodes': [e[0] for e in eps[:PER_TEAM]]}
json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
json.dump({str(k): v for k, v in episodes_by_sub.items()}, open(os.path.join(OUT, 'crawl.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('manifest:', {k: (v['submission'], v['n_episodes']) for k, v in manifest.items()}, flush=True)

for name, v in manifest.items():
    for ep in v['episodes']:
        p = os.path.join(OUT, f'episode-{ep}-replay.json')
        if not os.path.exists(p):
            subprocess.run(['kaggle', 'competitions', 'replay', str(ep), '-p', OUT], capture_output=True, timeout=300)
    print('downloaded', name, flush=True)
