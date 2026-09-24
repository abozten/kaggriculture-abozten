"""Land purchase days, first tomato day, early shops and result per top-team seat.

    python tools/landday.py REPLAY_DIR [TEAM_SUBSTRING]
"""
import glob, json, os, sys
sys.stdout.reconfigure(encoding='utf-8')
DIR = sys.argv[1]; TEAM = sys.argv[2] if len(sys.argv) > 2 else None
man = json.load(open(os.path.join(DIR, 'manifest.json'), encoding='utf-8'))
tops = set(man)
for p in sorted(glob.glob(os.path.join(DIR, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']; st = r['steps']
    for k, t in enumerate(names):
        if t not in tops or (TEAM and TEAM not in t):
            continue
        land = {}; tom = None
        for d in range(30):
            f = st[d * 24][0]['observation']['farms'][k]
            for q in f['unlocked_quadrants']:
                land.setdefault(q, d)
            if tom is None and any(isinstance(x, dict) and x.get('crop') == 'TOMATO' for row in f['tiles'] for x in row):
                tom = d
        o = st[-1][0]['observation']
        shops = o['town']['unlocked_shops'][:2]
        m = [o['farms'][i]['money'] for i in (k, 1 - k)]
        print(f"{t[:14]:14s} NE{land.get('NE','-'):>3} SW{land.get('SW','-'):>3} SE{land.get('SE','-'):>3} tom{tom if tom is not None else '-':>3}  {m[0]:7.0f} {m[1]:7.0f} {'W' if m[0]>m[1] else 'L'}  {shops}  vs {names[1-k][:14]}")
