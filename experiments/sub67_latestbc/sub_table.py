"""Per team x submission table for a dump directory: games, first/last time, win rate, mean margin.

The submission of a seat comes from the tape: top_bc tapes carry `subs` per seat; dsm_bc tapes carry `sub`
(DSM's seat) and `opp_sub`. Writes <data>/seat_subs.json ({"ep_seat": [sub, time]}) for make_latest.py.
Usage: python experiments/sub67_latestbc/sub_table.py [data6]
"""
import collections
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'submissions' / 'submission_67' / (sys.argv[1] if len(sys.argv) > 1 else 'data6')
TAPES = [ROOT / 'scratch' / 'top_bc' / 'tapes', ROOT / 'scratch' / 'dsm_bc' / 'tapes']


def tape_meta(ep):
    for d in TAPES:
        p = d / f'{ep}.json.gz'
        if p.exists():
            t = json.load(gzip.open(p, 'rt', encoding='utf-8'))
            t.pop('actions', None)
            return t
    raise FileNotFoundError(ep)


def seat_sub(t, seat):
    if 'subs' in t:
        return t['subs'].get(str(seat))
    return t['sub'] if seat == t['dsm_seat'] else t.get('opp_sub')


def main():
    rows = [json.loads(line) for line in (DATA / 'index.jsonl').open(encoding='utf-8')]
    cache = DATA / 'seat_subs.json'
    known = json.loads(cache.read_text()) if cache.exists() else {}
    metas = {}
    for r in rows:
        k = f"{r['ep']}_{r['seat']}"
        if k not in known:
            t = metas.get(r['ep']) or metas.setdefault(r['ep'], tape_meta(r['ep']))
            known[k] = [seat_sub(t, r['seat']), t.get('t', '')]
    cache.write_text(json.dumps(known))
    table = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        sub, t = known[f"{r['ep']}_{r['seat']}"]
        table[r['style']][sub].append((t, r['win'], r['money'][r['seat']] - r['money'][1 - r['seat']], r['names'][r['seat']]))
    for style in sorted(table):
        subs = table[style]
        name = collections.Counter(g[3] for v in subs.values() for g in v).most_common(1)[0][0]
        print(f'== style {style} {name.encode("ascii", "replace").decode()}  games {sum(map(len, subs.values()))}')
        for sub in sorted(subs, key=lambda s: min(g[0] for g in subs[s])):
            g = subs[sub]
            print(f'   {sub}  n {len(g):4d}  {min(x[0] for x in g)[:16]} .. {max(x[0] for x in g)[:16]}'
                  f'  win {sum(x[1] for x in g) / len(g):.2f}  margin {sum(x[2] for x in g) / len(g):+8.0f}')


if __name__ == '__main__':
    main()
