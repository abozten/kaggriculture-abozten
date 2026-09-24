"""Per-day farm anatomy of a team's seats in ladder replays (the replay twin of farmlog.py).

    python tools/daylog_replay.py REPLAY_DIR TEAM_SUBSTRING [max_games=3]

For each game: one row per day with money at the day start, quadrants, hires that day, unit-turns and
PASSes, and the tile census per quadrant (2-letter crop/animal codes).
"""
import collections, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from farmlog_common import census  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
DIR, TEAM = sys.argv[1], sys.argv[2]
MAXG = int(sys.argv[3]) if len(sys.argv) > 3 else 3
n = 0
for p in sorted(glob.glob(os.path.join(DIR, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']
    seats = [i for i, t in enumerate(names) if TEAM in t]
    if not seats:
        continue
    k = seats[0]
    st = r['steps']
    fin = st[-1][0]['observation']['farms']
    shops = st[-1][0]['observation']['town']['unlocked_shops']
    print(f'\n### {os.path.basename(p)} {names[k]} (seat {k}) vs {names[1-k]}: {fin[k]["money"]:.0f} / {fin[1-k]["money"]:.0f}  shops {shops[:4]}')
    hires = collections.Counter(); ops = collections.Counter(); idle = collections.Counter()
    buys = collections.defaultdict(collections.Counter)
    for t in range(1, len(st)):
        a = st[t][k].get('action') or {}
        day = (t - 1) // 24
        prev = st[t - 1][0]['observation']['farms'][k]
        units = [a.get('farmer') or ['PASS']] + list(a.get('hands') or [])
        for u in units[:1 + len(prev['hands'])]:
            ops[day] += 1
            idle[day] += (u or ['PASS'])[0] == 'PASS'
        for od in a.get('market') or []:
            if od and od[0] == 'HIRE':
                hires[day] += 1
            elif od and od[0] in ('BUY_SEED', 'BUY_ANIMAL', 'BUY_LAND'):
                buys[day][od[0][4:6] + ':' + (od[1][:3] if len(od) > 1 else '')] += od[2] if len(od) > 2 else 1
    for day in range(30):
        f = st[day * 24][0]['observation']['farms'][k]
        c = census(f)
        qtxt = '  '.join(f'{q}:' + ','.join(f'{a}{b}' for a, b in sorted(c[q].items())) for q in ('NW', 'NE', 'SW', 'SE') if q in c)
        print(f'd{day:2d} ${f["money"]:7.0f} hires{hires[day]:3d} unit-turns{ops[day]:4d} pass{idle[day]:4d}  {dict(buys[day])}\n      {qtxt}')
    n += 1
    if n >= MAXG:
        break
