"""Resumable paired evaluation of exported agents, with seed-cluster uncertainty."""
import contextlib
import hashlib
import io
import json
import multiprocessing as mp
import os
from pathlib import Path
import time
import traceback

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seed_list(label, count, excluded=()):
    seen = set(excluded)
    result, i = [], 0
    while len(result) < count:
        s = int.from_bytes(hashlib.sha256(f'entitybc-20260929-{label}-{i}'.encode()).digest()[:4], 'big') % 2147483646 + 1
        i += 1
        if s not in seen:
            result.append(s); seen.add(s)
    return result


def load_agent(path):
    from kaggle_environments.agent import get_last_callable
    call = get_last_callable(Path(path).read_text(encoding='utf-8'))
    inner = call.__globals__.get('act')
    return (lambda obs, cfg: inner(obs)) if inner is not None else call


def play(job):
    label, path, opp, opp_path, seed, seat = job
    row = dict(arm=label, opp=opp, seed=seed, seat=seat)
    try:
        from threadpoolctl import threadpool_limits
        with threadpool_limits(limits=1), contextlib.redirect_stdout(io.StringIO()):
            from kaggle_environments import make
            candidate, opponent = load_agent(path), load_agent(opp_path)
            calls, errors, times, messages = [0, 0], [0, 0], [[], []], []

            def wrap(fn, idx):
                def callback(obs, config):
                    calls[idx] += 1
                    t0 = time.perf_counter()
                    try:
                        return fn(obs, config)
                    except Exception:
                        errors[idx] += 1
                        if len(messages) < 3:
                            messages.append(traceback.format_exc()[-1500:])
                        return {'farmer': ['PASS'], 'hands': [], 'market': []}
                    finally:
                        times[idx].append(time.perf_counter() - t0)
                return callback

            a, b = wrap(candidate, 0), wrap(opponent, 1)
            env = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': seed,
                                                       'actTimeout': 1, 'runTimeout': 1000000}, debug=False)
            env.run([a, b] if seat == 0 else [b, a])
            last = env.steps[-1]
            rewards = [float(x.reward or 0) for x in last]
            turns = len(env.steps) - 1
            status = [x.status for x in last]
            row.update(me=rewards[seat], them=rewards[1 - seat], status=status, turns=turns,
                       calls=calls, errors=errors[0], opp_errors=errors[1], exception_messages=messages,
                       ms_mean=1000 * np.mean(times[0]), ms_max=1000 * max(times[0]),
                       opp_ms_max=1000 * max(times[1]), over_one_second=sum(t > 1 for t in times[0]))
            row['valid'] = not any(errors) and status == ['DONE', 'DONE'] and turns == 719 and calls == [turns, turns]
    except Exception:
        row.update(valid=False, error=traceback.format_exc()[-2000:])
    return row


def run(path, candidates, opponents, seeds, workers=2):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    import importlib.metadata
    signature = dict(candidates={k: sha(v) for k, v in candidates.items()},
                     opponents={k: sha(v) for k, v in opponents.items()}, seeds=list(seeds),
                     evaluator=sha(__file__), engine=importlib.metadata.version('kaggle-environments'),
                     episodeSteps=720, actTimeout=1, seats=[0, 1])
    manifest = path.with_suffix('.manifest.json')
    if manifest.exists():
        if json.loads(manifest.read_text()) != signature:
            raise ValueError('Evaluation inputs changed; use a new output directory: ' + str(path))
    else:
        manifest.write_text(json.dumps(signature, indent=2, sort_keys=True))
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            key = (r['arm'], r['opp'], r['seed'], r['seat'])
            if r.get('valid'):
                done.add(key)
            else:
                done.discard(key)
    jobs = [(a, p, o, q, s, seat) for s in seeds for o, q in opponents.items()
            for a, p in candidates.items() for seat in (0, 1) if (a, o, s, seat) not in done]
    print(f'{len(jobs)} remaining packaged games, {workers} workers', flush=True)
    if not jobs:
        return
    pool = mp.get_context('spawn').Pool(workers) if workers > 1 else None
    try:
        rows = pool.imap_unordered(play, jobs) if pool else map(play, jobs)
        t0 = time.time()
        with path.open('a', buffering=1) as f:
            for i, row in enumerate(rows, 1):
                f.write(json.dumps(row) + '\n')
                if not row['valid']:
                    print('INVALID:', row, flush=True)
                if i % 12 == 0 or i == len(jobs):
                    elapsed = time.time() - t0
                    print(f'{i}/{len(jobs)} games; elapsed {elapsed / 60:.1f} min; ETA {elapsed / i * (len(jobs) - i) / 60:.1f} min', flush=True)
    finally:
        if pool:
            pool.close(); pool.join()


def summarize(path, baseline='tile_vit', expected_seeds=None, expected_arms=None, expected_opps=None):
    # The latest attempt is authoritative, including a failed retry.
    latest = {}
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        latest[(r['arm'], r['opp'], r['seed'], r['seat'])] = r
    bad = [r for r in latest.values() if not r.get('valid')]
    print(f'{len(latest)} unique rows; {len(bad)} invalid (excluded, never counted as wins)')
    valid = {k: r for k, r in latest.items() if r.get('valid')}
    arms = sorted(expected_arms or {k[0] for k in latest})
    opponents = sorted(expected_opps or {k[1] for k in latest})
    seeds = sorted(expected_seeds or {k[2] for k in latest})
    marginal, paired = [], []
    for a in arms:
        for o in opponents:
            rows = [r for (arm, opp, _, _), r in valid.items() if (arm, opp) == (a, o)]
            if rows:
                margins = [r['me'] - r['them'] for r in rows]
                marginal.append(dict(arm=a, opp=o, games=len(rows), expected_games=2 * len(seeds),
                                     wins=sum((m > 0) + .5 * (m == 0) for m in margins),
                                     mean_margin=float(np.mean(margins)), ms_max=max(r['ms_max'] for r in rows)))
        if a == baseline:
            continue
        # For pooled inference require both seats against EVERY opponent for each seed.
        for label, opps in [(o, [o]) for o in opponents] + [('ALL', opponents)]:
            deltas = []
            for s in seeds:
                keys = [(x, o, s, seat) for o in opps for seat in (0, 1) for x in (a, baseline)]
                if all(k in valid for k in keys):
                    ds = []
                    for o in opps:
                        for seat in (0, 1):
                            r, b = valid[a, o, s, seat], valid[baseline, o, s, seat]
                            ds.append((r['me'] - r['them']) - (b['me'] - b['them']))
                    deltas.append(np.mean(ds))
            n = len(deltas)
            low = high = None
            if n >= 2:
                rng = np.random.default_rng(19)
                boot = rng.choice(deltas, (10000, n), replace=True).mean(1)
                low, high = map(float, np.quantile(boot, [.025, .975]))
            paired.append(dict(arm=a, opp=label, complete_seeds=n, expected_seeds=len(seeds),
                               delta=float(np.mean(deltas)) if n else None, ci95_low=low, ci95_high=high,
                               complete=n == len(seeds)))
    result = dict(marginal=marginal, paired=paired, invalid=len(bad),
                  status='experimental_not_promoted', interval='bootstrap over seeds, both seats averaged; pooled opponents clustered by seed')
    Path(path).with_suffix('.summary.json').write_text(json.dumps(result, indent=2))
    return result


def select_finalist(summary, baseline='tile_vit'):
    # Freeze selection from development only. A negative winner is still explicitly experimental.
    available = [r for r in summary['paired'] if r['opp'] == 'ALL' and r['complete'] and r['arm'] != baseline]
    if summary['invalid'] or not available:
        raise ValueError('Finish valid development pairs before choosing the holdout finalist')
    return max(available, key=lambda r: (r['delta'], r['arm']))['arm']
