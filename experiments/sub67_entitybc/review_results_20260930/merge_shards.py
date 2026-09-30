"""Merge complete, valid disjoint shard rows into the original holdout file."""
import json

from eval_shard import HERE, key, rows


if __name__ == '__main__':
    target = HERE / 'holdout.jsonl'
    old = rows(target)
    seen = {key(r) for r in old if r.get('valid')}
    add = []
    for shard in range(4):
        path = HERE / f'holdout_shard_{shard}_of_4.jsonl'
        for r in rows(path):
            if r.get('valid') and key(r) not in seen:
                add.append(r)
                seen.add(key(r))
    with target.open('a', buffering=1) as f:
        for r in add:
            f.write(json.dumps(r) + '\n')
    print('merged', len(add), 'valid rows;', len(seen), 'total unique valid rows', flush=True)
