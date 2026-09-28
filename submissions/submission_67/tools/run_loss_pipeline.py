"""Reproduce the isolated C++ counterfactual and GPU pilot for Sub 67 losses.

Download the ten replay IDs listed in validation/live_loss_review_56619169.md
into validation/rl67 first. Run this from anywhere with Python. Outputs stay in
validation/rl67 and build/order_bandit. No submission or source policy is changed.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

S67 = Path(__file__).resolve().parents[1]
ROOT = S67.parents[1]
TOOLS = S67 / 'tools'
OUT = S67 / 'validation' / 'rl67'
TRACES = OUT / 'traces'
HOLDOUT = (114405701, 114540402)


def run(args, stdout=None):
    print('RUN', ' '.join(map(str, args)), flush=True)
    env = os.environ.copy()
    env['PATH'] = r'C:\msys64\ucrt64\bin;C:\msys64\usr\bin;' + env['PATH']
    if stdout is None:
        subprocess.run([str(a) for a in args], cwd=ROOT, env=env, check=True)
    else:
        with stdout.open('w', encoding='utf-8') as file:
            subprocess.run([str(a) for a in args], cwd=ROOT, env=env, check=True, stdout=file)


def main():
    replays = sorted(OUT.glob('episode-*-replay.json*'))
    if len(replays) != 10:
        raise ValueError(f'expected ten downloaded loss replays in {OUT}; found {len(replays)}')
    run([sys.executable, TOOLS / 'loss_to_trace.py', OUT, TRACES])
    traces = sorted(TRACES.glob('*.txt'))
    if len(traces) != 10:
        raise ValueError(f'expected ten traces; found {len(traces)}')
    compiler = Path(r'C:\msys64\ucrt64\bin\g++.exe')
    for name in ('validate', 'sell_screen', 'sell_oracle', 'order_oracle'):
        source = ROOT / 'fastsim_cpp' / 'validate.cpp' if name == 'validate' else TOOLS / f'{name}.cpp'
        run([compiler, '-O3', '-march=native', '-std=c++17', '-static', '-o', OUT / f'{name}.exe', source])
    run([OUT / 'validate.exe', *traces], OUT / 'validate.txt')
    if (OUT / 'validate.txt').read_text(encoding='utf-8').count('PASS') != 10:
        raise RuntimeError('C++ trace parity failed')
    run([OUT / 'sell_screen.exe', *traces], OUT / 'sell_screen.txt')
    run([OUT / 'sell_oracle.exe', *traces], OUT / 'sell_oracle.csv')
    run([OUT / 'order_oracle.exe', *traces], OUT / 'order_oracle.csv')
    run([sys.executable, TOOLS / 'train_sell.py', OUT / 'sell_oracle.csv', OUT / 'sell_value.npz'], OUT / 'train_sell.log')
    run([sys.executable, TOOLS / 'train_order_bandit.py', OUT / 'order_oracle.csv', OUT / 'order_bandit.npz'],
        OUT / 'train_order_bandit.log')
    run([sys.executable, TOOLS / 'build_order_bandit.py', OUT / 'order_bandit.npz'])
    results = []
    for ep in HOLDOUT:
        path = next(p for p in replays if f'-{ep}-' in p.name)
        for build in ('s67_v2f', 's67_order_bandit'):
            print('EVAL', ep, build, flush=True)
            proc = subprocess.run([sys.executable, str(TOOLS / 'loss_eval.py'), build, str(path)],
                                  cwd=ROOT, capture_output=True, text=True, check=True)
            results.append(json.loads(proc.stdout.splitlines()[-1]))
    (OUT / 'heldout_tape_eval.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results, indent=2), flush=True)
    by_episode = {(r['episode'], r['build']): r for r in results}
    deltas = {ep: by_episode[(ep, 's67_order_bandit')]['margin'] - by_episode[(ep, 's67_v2f')]['margin']
              for ep in HOLDOUT}
    status = 'REJECTED' if any(d < 0 for d in deltas.values()) else 'INCOMPLETE'
    (OUT / 'decision.json').write_text(json.dumps(dict(status=status, heldout_margin_deltas=deltas,
                                                       promoted=False), indent=2), encoding='utf-8')
    print(status, 'experimental, not promoted; heldout deltas', deltas, flush=True)


if __name__ == '__main__':
    main()
