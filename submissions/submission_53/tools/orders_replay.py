"""Step-level market orders + money of a team's seat in ladder replays, for a step range.

    python tools/orders_replay.py REPLAY_DIR TEAM_SUBSTRING FROM TO [max_games=1] [ops=HIRE,BUY_LAND,...]
"""
import glob, json, os, sys

sys.stdout.reconfigure(encoding='utf-8')
DIR, TEAM, A, B = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
MAXG = int(sys.argv[5]) if len(sys.argv) > 5 else 1
OPS = set(sys.argv[6].split(',')) if len(sys.argv) > 6 else None
n = 0
for p in sorted(glob.glob(os.path.join(DIR, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']
    seats = [i for i, t in enumerate(names) if TEAM in t]
    if not seats:
        continue
    k = seats[0]; st = r['steps']
    print(f'\n### {os.path.basename(p)} {names[k]} vs {names[1-k]}')
    for t in range(A, min(B, len(st) - 1) + 1):
        o = st[t - 1][0]['observation']
        a = st[t][k].get('action') or {}
        m = [od for od in (a.get('market') or []) if not OPS or od[0] in OPS]
        if m:
            f = o['farms'][k]
            print(f't{t:3d} d{(t)//24} h{t%24:2d} ${f["money"]:6.0f} hands{len(f["hands"]):2d} {m}')
    n += 1
    if n >= MAXG:
        break
