"""Convert downloaded Sub 67 Kaggle replays to exact C++ action traces.

Usage: python submissions/submission_67/tools/loss_to_trace.py REPLAY_DIR OUT_DIR
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import replaylib as RL  # noqa: E402  (compacted .json.zst replays)
sys.path.insert(0, str(ROOT / 'fastsim_cpp'))
import export_trace as X  # noqa: E402


def convert(path, out_dir):
    if path.suffix == '.zst':
        replay = RL.load(path, full=True)
    else:
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rt', encoding='utf-8') as stream:
            replay = json.load(stream)
    steps = replay['steps']
    cfg = replay['configuration']
    seed = replay['info']['seed']
    teams = replay['info']['TeamNames']
    if teams.count('abozten') != 1:
        raise ValueError(f'expected one abozten seat in {path}')
    seat = teams.index('abozten')
    keys = ('episodeSteps', 'boardSize', 'startingMoney', 'maxMarketOrdersPerTurn', 'turnsPerDay',
            'shedCapacity', 'weedSpawnChance', 'townShopUnlockInterval', 'townShopSellInterval',
            'townCenterSellInterval', 'farmHandCostMult')
    lines = [f'{seed} {len(steps) - 1}', 'CONFIG ' + ' '.join(str(cfg[k]) for k in keys)]
    for t in range(len(steps) - 1):
        for p in (0, 1):
            act = steps[t + 1][p].get('action') or {}
            units = [act.get('farmer') or ['PASS']] + list(act.get('hands') or [])
            orders = list(act.get('market') or [])
            parts = [len(units), len(orders)]
            for unit in units:
                parts.extend(X.enc_unit(unit))
            for order in orders:
                parts.extend(X.enc_order(order))
            lines.append(' '.join(map(str, parts)))
    lines.append('TRUTH')
    for state in steps:
        obs = state[0]['observation']
        lines.append(' '.join(map(str, [*(int(f['money']) for f in obs['farms']),
                                         *(int(obs['market']['inventory'][it]) for it in X.ITEMS[:9])])))
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f'{replay["info"]["EpisodeId"]}_seat{seat}.txt'
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return out


if __name__ == '__main__':
    source, dest = map(Path, sys.argv[1:3])
    for path in sorted(source.glob('episode-*-replay.json*')):
        print(convert(path, dest), flush=True)
