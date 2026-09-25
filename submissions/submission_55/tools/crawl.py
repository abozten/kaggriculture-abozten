#!/usr/bin/env python3
"""Crawl the ladder episode graph by submission id, best-first toward high-rated teams.

    python tools/crawl.py LEADERBOARD.csv OUT.jsonl SEED_SUB [SEED_SUB ...] [--calls N] [--top K]

The episode listing of any submission is public and names both agents' submission and team ids,
so starting from our own submissions we can reach the top teams' current submissions and list
their games. Priority = the better (lower) leaderboard rank of the submission's team; submissions
of teams outside the leaderboard CSV get rank 99999. One jsonl row per episode (deduplicated),
resumable: submissions already expanded are recorded in OUT.jsonl.done.
"""
import csv, heapq, json, sys, time
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi


def main():
    args, calls, top = [], 400, 60
    it = iter(sys.argv[1:])
    for a in it:
        if a == '--calls':
            calls = int(next(it))
        elif a == '--top':
            top = int(next(it))
        else:
            args.append(a)
    lb, out, seeds = args[0], Path(args[1]), [int(s) for s in args[2:]]
    rank = {}
    with open(lb, encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            rank[int(r['TeamId'])] = int(r['Rank'])
    done_f = Path(str(out) + '.done')
    done = set(int(x) for x in done_f.read_text().split()) if done_f.exists() else set()
    seen_ep = set()
    frontier, queued = [], set()
    if out.exists():
        for line in out.open(encoding='utf-8'):
            e = json.loads(line)
            seen_ep.add(e['id'])
            for a in e['agents']:
                if a['sub'] not in done and a['sub'] not in queued:
                    heapq.heappush(frontier, (rank.get(a['team'], 99999), a['sub'])); queued.add(a['sub'])
    for s in seeds:
        if s not in done and s not in queued:
            heapq.heappush(frontier, (0, s)); queued.add(s)
    api = KaggleApi(); api.authenticate()
    n = 0
    with out.open('a', encoding='utf-8') as fo, done_f.open('a') as fd:
        while frontier and n < calls:
            pr, sub = heapq.heappop(frontier)
            if pr > top and pr != 0:
                break
            try:
                eps = api.competition_list_episodes(sub)
            except Exception as ex:
                print('ERR', sub, ex, flush=True); time.sleep(5); continue
            n += 1
            new = 0
            for e in eps:
                if e.id in seen_ep:
                    continue
                seen_ep.add(e.id); new += 1
                row = dict(id=e.id, t=str(e.create_time), type=str(e.type), state=str(e.state),
                           agents=[dict(sub=a.submission_id, team=a.team_id, name=a.team_name, idx=a.index,
                                        reward=a.reward, rank=rank.get(a.team_id)) for a in e.agents])
                fo.write(json.dumps(row, ensure_ascii=False) + '\n')
                for a in row['agents']:
                    if a['sub'] not in done and a['sub'] not in queued:
                        heapq.heappush(frontier, (rank.get(a['team'], 99999), a['sub'])); queued.add(a['sub'])
            fo.flush(); fd.write('%d\n' % sub); fd.flush(); done.add(sub)
            print('call %d sub %d rank %s eps %d new %d frontier %d' % (n, sub, pr, len(eps), new, len(frontier)), flush=True)
    print('done', n, 'calls', len(seen_ep), 'episodes', flush=True)


if __name__ == '__main__':
    main()
