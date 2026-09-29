"""Bounded CPU checks for model padding, gradients, export, splits and interrupted resume.

Run from the repository root: python experiments/sub67_entitybc/smoke_test.py [--games]
--games adds two full games of tiny exported models (plumbing, not strength evidence).
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
os.environ['S67_SRC'] = str(HERE / 'src')
os.environ['S67_NSTYLE'] = '32'
os.environ['S67_OPP_DETAIL'] = '0'
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / 'src'))
import numpy as np
import torch
import entity_bc as X
import evaluate as E
from np_policy import NpNet


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--games', action='store_true')
    args = parser.parse_args()
    torch.set_num_threads(1)
    work = ROOT / 'artifacts' / ('entitybc_smoke_' + time.strftime('%Y%m%d_%H%M%S'))
    work.mkdir(parents=True)
    data = work / 'data'; data.mkdir()
    source = ROOT / 'submissions/submission_67/data4'
    selected = {}
    for line in (source / 'index.jsonl').read_text().splitlines():
        m = json.loads(line)
        if not m['ok'] or m['style'] != 0:
            continue
        split = 'train' if m['ep'] % 20 else 'cal' if m['ep'] % 40 == 0 else 'val'
        selected.setdefault(split, m)
        if len(selected) == 3:
            break
    assert len(selected) == 3
    index = []
    for m in selected.values():
        original = np.load(source / f"{m['ep']}_{m['seat']}.npz")
        rows = np.linspace(0, len(original['grid']) - 1, 8, dtype=int)
        ix = np.flatnonzero(np.isin(original['ut'], rows))
        arrays = dict(grid=original['grid'][rows], glob=original['glob'][rows], mlab=original['mlab'][rows],
                      ut=np.searchsorted(rows, original['ut'][ix]).astype(np.int32),
                      units=original['units'][ix], ulab=original['ulab'][ix])
        np.savez_compressed(data / f"{m['ep']}_{m['seat']}.npz", **arrays)
        index.append(dict(m, turns=len(rows), units=len(ix)))
    (data / 'index.jsonl').write_text(''.join(json.dumps(m) + '\n' for m in index))
    d = X.Data(str(data), dev='cpu', threads=1, host_grid=True)
    assert len(d.train_games) == len(d.cal_games) == len(d.val_games) == 1
    report = {'status': 'smoke_only_not_strength_evidence', 'arms': {}}

    # Synthetic two-turn batch with 1 and 3 units exercises key-padding masks.
    grid = torch.zeros(2, X.F.NCH, 10, 10, dtype=torch.int8)
    glob = torch.zeros(2, X.F.NG)
    u = torch.zeros(4, X.F.NU, dtype=torch.long)
    u[:, 0] = torch.tensor([0, 0, 1, 2]); u[:, 1] = torch.tensor([1, 1, 2, 3])
    u[2, 3] = 5; u[3, 4] = 5
    ut = torch.tensor([0, 1, 1, 1])
    packages = {}
    for name, original in X.ARMS.items():
        cfg = dict(original, d=32, layers=2, heads=4)
        torch.manual_seed(7)
        net = X.Model(cfg, X.F.NG).eval()
        assert not torch.equal(net.trunk.enc.layers[0].self_attn.in_proj_weight,
                               net.trunk.enc.layers[1].self_attn.in_proj_weight)
        with torch.no_grad():
            both = net(grid, glob, None, None, 2, 1, ut, u, None)
            for i in range(2):
                uu = u[ut == i]
                single = net(grid[i:i + 1], glob[i:i + 1], None, None, 1, 1,
                             torch.zeros(len(uu), dtype=torch.long), uu, None)
                torch.testing.assert_close(both[0][ut == i], single[0], rtol=1e-4, atol=1e-5)
                torch.testing.assert_close(both[1][i:i + 1], single[1], rtol=1e-4, atol=1e-5)
            changed = u.clone(); changed[2, 3:], changed[3, 3:] = u[3, 3:].clone(), u[2, 3:].clone()
            swapped = net(grid, glob, None, None, 2, 1, ut, changed, None)
            effect = float((both[0][1] - swapped[0][1]).abs().max())
            assert effect > 1e-7 if cfg['entities'] else effect == 0
        net.train()
        a, m, _ = net(grid, glob, None, None, 2, 1, ut, u, None)
        (a.square().mean() + m.square().mean()).backward()
        assert all(torch.isfinite(p.grad).all() for p in net.parameters() if p.grad is not None)
        if cfg['entities']:
            assert net.trunk.uin.weight.grad.abs().sum() > 0
        pt = work / (name + '.pt')
        X.atomic_torch(pt, dict(cfg=cfg, ng=X.F.NG, tau=[.5] * X.F.NM, net=net.state_dict()))
        report['arms'][name] = dict(inventory_swap_effect=effect, **X.parity(pt, d, count=8))
        packages[name] = X.export(pt, work / name / 'main.py')
        compile(Path(packages[name]).read_text(), packages[name], 'exec')

    # Save a real checkpoint and interrupt immediately afterwards; then resume.
    cfg = dict(X.ARMS['worker_vit'], d=16, layers=1, heads=4)
    save = X.atomic_torch
    interrupted = [False]

    def disconnect(path, obj):
        save(path, obj)
        if str(path).endswith('.ckpt') and obj['epoch'] == 0 and not interrupted[0]:
            interrupted[0] = True
            raise RuntimeError('simulated disconnect')

    X.atomic_torch = disconnect
    try:
        try:
            X.train(d, 'resume', cfg, work, {'test': True}, epochs=2, batch=4)
        except RuntimeError as ex:
            assert str(ex) == 'simulated disconnect'
    finally:
        X.atomic_torch = save
    result = X.train(d, 'resume', cfg, work, {'test': True}, epochs=2, batch=4)
    assert len(result['hist']) == 2
    X.train(d, 'resume', cfg, work, {'test': True}, epochs=2, batch=4)
    try:
        X.train(d, 'resume', cfg, work, {'test': True}, epochs=3, batch=4)
        raise AssertionError('Changed schedule was accepted')
    except ValueError as ex:
        assert 'inputs changed' in str(ex)
    complete = X.train(d, 'uninterrupted', cfg, work, {'test': True}, epochs=2, batch=4)
    a = torch.load(work / 'resume.pt', weights_only=False)['net']
    b = torch.load(work / 'uninterrupted.pt', weights_only=False)['net']
    for key in a:
        torch.testing.assert_close(a[key], b[key], atol=0, rtol=0)
    report['resume_matches_uninterrupted'] = True

    # Incomplete seats must not contribute to paired uncertainty.
    rows = []
    for arm, margin in [('tile_vit', 10), ('worker_vit', 20)]:
        for seed in (1, 2):
            for seat in (0, 1):
                if arm == 'worker_vit' and seed == 2 and seat == 1:
                    continue
                rows.append(dict(arm=arm, opp='test', seed=seed, seat=seat, valid=True,
                                 me=margin, them=0, ms_max=1))
    p = work / 'incomplete.jsonl'; p.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    summary = E.summarize(p, expected_seeds=[1, 2])
    assert all(r['complete_seeds'] == 1 and not r['complete'] for r in summary['paired'])
    report['incomplete_pairs_excluded'] = True
    report['games'] = []
    if args.games:
        for seat in (0, 1):
            r = E.play(('worker_hybrid', packages['worker_hybrid'], 'tile_vit', packages['tile_vit'], 2912026, seat))
            report['games'].append(r)
            assert r['valid'], r
    X.atomic_json(work / 'report.json', report)
    print('PASS', work / 'report.json')


if __name__ == '__main__':
    main()
