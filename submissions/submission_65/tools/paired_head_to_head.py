#!/usr/bin/env python3
"""Paired both-seat H2H screen for Sub65 against frozen local builds and public agents."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_58', 'tools'))
sys.path.insert(0, ROOT)
import gauntlet
import gauntlet_fast

AGENTS = {
    'sub65': os.environ.get('SUB65_AGENT_PATH', 'submissions/submission_65/dist/main.py'),
    'sub58': 'submissions/submission_58/dist/main.py',
    'sub62': 'submissions/submission_62/dist/main.py',
    'sub63': 'submissions/submission_63/dist/main.py',
    'cha22': 'other_people/cha22/main.py',
    'herd_safe': 'other_people/herd_safe_v3/main.py',
    'pop_robust': 'other_people/pop_robust/main.py',
    'v57': 'other_people/v57/main.py',
    'pipe16': 'other_people/pipe16/main.py',
}


def initialize():
    gauntlet.AGENTS.update(AGENTS)
    import rg
    rg.crn_patch()


def summarize(path):
    rows = [json.loads(line) for line in open(path, encoding='utf-8') if line.strip()]
    by = {}
    for name in AGENTS:
        if name == 'sub65':
            continue
        outcomes = []
        margins = []
        for r in rows:
            if 'm' not in r or r.get('status') != ['DONE', 'DONE']:
                continue
            if r['a'] == 'sub65' and r['b'] == name:
                me, opp = r['m']
            elif r['b'] == 'sub65' and r['a'] == name:
                opp, me = r['m']
            else:
                continue
            d = me - opp
            outcomes.append(1 if d > 0 else (0.5 if d == 0 else 0))
            margins.append(d)
        by[name] = {'wins': sum(x == 1 for x in outcomes), 'draws': sum(x == 0.5 for x in outcomes),
                    'losses': sum(x == 0 for x in outcomes), 'games': len(outcomes),
                    'win_pct': 100 * sum(outcomes) / len(outcomes) if outcomes else None,
                    'mean_margin': sum(margins) / len(margins) if margins else None}
    print(json.dumps(by, indent=2))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'report':
        summarize(sys.argv[2]); return
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'submissions', 'submission_65', 'runs', 'h2h_screen.jsonl')
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    # Use a serial loop by default because Windows process pipes can be denied
    # in this workspace. Pass a non-1 worker count only in an unrestricted shell.
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    seed0 = int(os.environ.get('H2H_SEED_BASE', '424243'))
    seed_file = os.environ.get('H2H_SEEDS_JSON')
    if seed_file:
        loaded = json.load(open(seed_file, encoding='utf-8-sig'))
        seeds = [int(row['seed'] if isinstance(row, dict) else row) for row in loaded][:n]
    else:
        seeds = [seed0 + 104729 * i for i in range(n)]
    requested = os.environ.get('H2H_OPPONENTS')
    opponents = requested.split(',') if requested else [x for x in AGENTS if x != 'sub65']
    jobs = [(a, b, seed) for opp in opponents for seed in seeds for a, b in (('sub65', opp), (opp, 'sub65'))]
    done = set()
    if os.path.exists(out):
        for line in open(out, encoding='utf-8'):
            r = json.loads(line)
            if 'm' in r:
                done.add((r['a'], r['b'], r['seed']))
    jobs = [j for j in jobs if j not in done]
    print(f'running {len(jobs)} games; opponents={opponents}; seeds={seeds}', flush=True)
    t0 = time.time()
    if workers == 1:
        initialize()
        iterator = (gauntlet_fast.play(job) for job in jobs)
        with open(out, 'a', encoding='utf-8') as f:
            for i, result in enumerate(iterator, 1):
                f.write(json.dumps(result) + '\n'); f.flush()
                if i % 4 == 0 or 'error' in result:
                    print(f'{i}/{len(jobs)} elapsed={time.time()-t0:.0f}s {result.get("a")} vs {result.get("b")} {result.get("m", result.get("error"))}', flush=True)
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=initialize) as pool, open(out, 'a', encoding='utf-8') as f:
            futures = [pool.submit(gauntlet_fast.play, job) for job in jobs]
            for i, future in enumerate(as_completed(futures), 1):
                result = future.result()
                f.write(json.dumps(result) + '\n'); f.flush()
                if i % 8 == 0 or 'error' in result:
                    print(f'{i}/{len(jobs)} elapsed={time.time()-t0:.0f}s {result.get("a")} vs {result.get("b")} {result.get("m", result.get("error"))}', flush=True)
    summarize(out)

if __name__ == '__main__':
    main()
