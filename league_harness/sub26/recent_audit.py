"""Fetch a chronological recent field, retaining wins as regression controls."""
import argparse
import collections
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def history():
    sub26_file = (HERE / 'live_sub26.json') if (HERE / 'live_sub26.json').exists() else (HERE.parent / 'live_sub26.json')
    raw = json.loads(sub26_file.read_text())

    teams = {t['id']: t['teamName'] for t in raw['teams']}
    rows = []
    for episode in raw['episodes']:
        agents = episode.get('agents', [])
        us = next((a for a in agents if a.get('submissionId') == 56237494), None)
        them = next((a for a in agents if a.get('teamId') != 16709492), None)
        if not us or not them or us.get('reward') is None or them.get('reward') is None:
            continue
        rows.append(dict(episode=episode['id'], date=episode['createTime'],
                         seat=us.get('index', 0), margin=us['reward'] - them['reward'],
                         rating=us.get('updatedScore'), opp=teams.get(them['teamId']),
                         opp_sub=them['submissionId']))
    return sorted(rows, key=lambda r: r['date'])


def main():
    sys.stdout.reconfigure(errors='backslashreplace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--count', type=int, default=100)
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--label', default='recent')
    args = parser.parse_args()
    rows = history()
    (HERE / 'sub26_history.json').write_text(json.dumps(rows, indent=1))
    for day in sorted({r['date'][:10] for r in rows}):
        subset = [r for r in rows if r['date'].startswith(day)]
        print(day, 'games', len(subset), 'wins', sum(r['margin'] > 0 for r in subset),
              'rating', round(subset[-1]['rating'], 1), flush=True)
    end = len(rows) - args.offset
    selected = rows[max(0, end - args.count):end]
    (HERE / f'sub26_{args.label}.json').write_text(json.dumps(selected, indent=1))
    print('Selected', len(selected), 'losses', sum(r['margin'] < 0 for r in selected), flush=True)
    if not args.download:
        return
    dest = HERE / f'dl_sub26_{args.label}'
    dest.mkdir(exist_ok=True)

    def fetch(row):
        eid = row['episode']
        path = dest / f'episode-{eid}-replay.json'
        if not path.exists():
            result = subprocess.run(['kaggle', 'competitions', 'replay', str(eid), '-p', str(dest), '-q'],
                                    capture_output=True, timeout=120)
            if result.returncode or not path.exists():
                return eid, False, result.stderr.decode(errors='replace')[-300:]
        return eid, True, ''

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for n, (eid, ok, error) in enumerate(pool.map(fetch, selected), 1):
            print(f'{n}/{len(selected)} episode {eid}: {"ok" if ok else error}', flush=True)


if __name__ == '__main__':
    main()
