"""Labor efficiency of each team's seats in ladder replays, days 11-27 (sub 52's eff.py yardstick).

    python submissions/submission_52/tools/replay_labor.py REPLAY_DIR [TEAM_SUBSTRING|-] [max_games_per_team=4]

ops = unit actions other than moves and PASS; unit-turns = every unit's turn. Also units/day and
effective ops (the action changed the unit's tile, inventory or the shed: approximated by op kinds
that cannot be no-ops given the replay's next state is not re-simulated -> reported raw).
"""
import collections, glob, json, os, sys
sys.stdout.reconfigure(encoding='utf-8')
DIR = sys.argv[1]; TEAM = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != '-' else None
MAXG = int(sys.argv[3]) if len(sys.argv) > 3 else 4
MOVES = {'NORTH', 'SOUTH', 'EAST', 'WEST'}
agg = collections.defaultdict(lambda: collections.Counter())
seen = collections.Counter()
for p in sorted(glob.glob(os.path.join(DIR, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']; st = r['steps']
    for k, t in enumerate(names):
        if (TEAM and TEAM not in t) or seen[t] >= MAXG:
            continue
        seen[t] += 1
        a = agg[t]; a['games'] += 1
        fin = st[-1][0]['observation']['farms']; a['money'] += fin[k]['money']; a['win'] += fin[k]['money'] > fin[1 - k]['money']
        for i in range(11 * 24, 28 * 24):
            prev = st[i][0]['observation']['farms'][k]
            act = st[i + 1][k].get('action') or {}
            units = [act.get('farmer') or ['PASS']] + list(act.get('hands') or [])
            n = 1 + len(prev['hands'])
            if i % 24 == 2:
                a['units'] += n
            for u in units[:n]:
                op = (u or ['PASS'])[0]
                a['turns'] += 1
                a['moves' if op in MOVES else 'pass' if op == 'PASS' else 'ops'] += 1
                a['op:' + op] += 1
rows = []
for t, a in agg.items():
    d = 17 * a['games']
    rows.append((a['ops'] / a['turns'], t, a))
for eff, t, a in sorted(rows, reverse=True):
    d = 17 * a['games']
    top = ' '.join(f"{k[3:]}={a[k]/d:.0f}" for k in ('op:WATER', 'op:HARVEST', 'op:FEED', 'op:CARE', 'op:COLLECT_FERTILIZER', 'op:PLANT', 'op:FERTILIZE', 'op:PICKUP', 'op:PLACE', 'op:DROP', 'op:DIG'))
    print(f"{t[:18]:18s} n{a['games']:2d} win{a['win']:2d} ${a['money']/a['games']:7.0f}  units/day {a['units']/d:4.1f}  ops/unit-turn {eff:.2f}  moves/op {a['moves']/max(1,a['ops']):.2f}  pass/day {a['pass']/d:5.1f}  per day: {top}")
