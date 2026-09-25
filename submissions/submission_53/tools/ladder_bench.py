"""Ladder bench: replay the actual ladder worlds locally against the identified opponents.

Kaggle replays record the world seed (info.seed), and `seed=info.seed` reproduces a ladder game
exactly (sub 53 vs cha22, ep 113162845: $61,932 vs $66,196 locally and on the ladder).
Opponents are identified by re-feeding their observations to public agents (longest exact action
prefix, runs/ident_sub53lad.jsonl): >= 700 steps is the agent itself, >= MIN_PROXY a fork of it
(used as a proxy). Unidentified opponents are skipped.

    python tools/ladder_bench.py worlds IDENT.jsonl REPLAY_DIR OUT_WORLDS.json
    python tools/ladder_bench.py jobs WORLDS.json CAND1,CAND2 OUT_JOBS.json [exact|proxy] [both]
    python tools/gauntlet_fast.py --jobs OUT_JOBS.json OUT.jsonl
    python tools/paired.py BASE CAND OUT.jsonl

`both` also plays each world with the seats swapped (twice the games, same worlds).
"""
import json, os, sys

MIN_PROXY = 100
SKIP = {'song_icefire'}   # its file's last callable is not the agent


def worlds(ident, rdir, out):
    rows = []
    for line in open(ident, encoding='utf-8'):
        r = json.loads(line)
        if 'error' in r:
            continue
        m = {k: v for k, v in r['match'].items() if k not in SKIP}
        best = max(m, key=m.get)
        if m[best] < MIN_PROXY:
            continue
        d = json.load(open(os.path.join(rdir, r['f'])))
        names = d['info']['TeamNames']
        seat = [i for i in (0, 1) if 'abozten' in names[i].lower()][0]
        rows.append(dict(f=r['f'], seed=d['info']['seed'], seat=seat, opp=best, exact=m[best] >= 700,
                         margin=r['margin'], team=r['opp']))
    json.dump(rows, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(rows), 'worlds;', sum(w['exact'] for w in rows), 'exact')


def jobs(wfile, cands, out, which='proxy', both=False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import gauntlet
    ws = [w for w in json.load(open(wfile, encoding='utf-8')) if (which == 'proxy' or w['exact']) and w['opp'] in gauntlet.AGENTS]
    js = []
    for c in cands:
        for w in ws:
            seats = (w['seat'], 1 - w['seat']) if both else (w['seat'],)
            for s in seats:
                js.append([c, w['opp'], w['seed']] if s == 0 else [w['opp'], c, w['seed']])
    json.dump(js, open(out, 'w'))
    print(len(js), 'jobs over', len(ws), 'worlds')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'worlds':
        worlds(a[1], a[2], a[3])
    else:
        jobs(a[1], a[2].split(','), a[3], a[4] if len(a) > 4 else 'proxy', len(a) > 5 and a[5] == 'both')
