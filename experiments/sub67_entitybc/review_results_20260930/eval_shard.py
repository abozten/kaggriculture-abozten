"""Independent Windows-safe holdout worker; writes only its own shard log."""
import argparse
import json
from pathlib import Path
import time

from resume_holdout import HERE, E, candidates, opponents, manifest


def key(row):
    return (row['arm'], row['opp'], row['seed'], row['seat'])


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def jobs_for(shard, shards):
    all_jobs = [(a, p, o, q, s, seat)
                for s in manifest['seeds'] for o, q in opponents.items()
                for a, p in candidates.items() for seat in (0, 1)]
    return [job for i, job in enumerate(all_jobs) if i % shards == shard]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--shard', type=int, required=True)
    cli.add_argument('--shards', type=int, default=4)
    cli.add_argument('--limit', type=int, default=0)
    args = cli.parse_args()
    assert 0 <= args.shard < args.shards
    path = HERE / f'holdout_shard_{args.shard}_of_{args.shards}.jsonl'
    seen = {key(r) for r in rows(HERE / 'holdout.jsonl') if r.get('valid')}
    seen |= {key(r) for r in rows(path) if r.get('valid')}
    pending = [j for j in jobs_for(args.shard, args.shards) if (j[0], j[2], j[4], j[5]) not in seen]
    if args.limit:
        pending = pending[:args.limit]
    print(args.shard, 'pending', len(pending), flush=True)
    started = time.time()
    with path.open('a', buffering=1) as out:
        for i, job in enumerate(pending, 1):
            result = E.play(job)
            out.write(json.dumps(result) + '\n')
            if not result.get('valid') or i % 4 == 0 or i == len(pending):
                elapsed = time.time() - started
                eta = elapsed / i * (len(pending) - i)
                print(args.shard, i, '/', len(pending), 'valid', result.get('valid'),
                      'arm', result['arm'], 'opp', result['opp'], 'seed', result['seed'],
                      'seat', result['seat'], 'elapsed_min', round(elapsed / 60, 1),
                      'eta_min', round(eta / 60, 1), flush=True)

