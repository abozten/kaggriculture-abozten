"""Execute notebook setup/training/export on a tiny local CUDA fixture.

Game rows are synthetic ONLY to exercise selection/report cells; smoke_test.py --games checks the real engine.
Requires a preceding smoke_test.py run. No Colab mount, installation, or external download is performed.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time
import types
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def main():
    fixture = sorted((ROOT / 'artifacts').glob('entitybc_smoke_*/report.json'))[-1].parent
    work = ROOT / 'artifacts' / ('entitybc_notebook_smoke_' + time.strftime('%Y%m%d_%H%M%S'))
    drive = work / 'drive'; drive.mkdir(parents=True)
    with zipfile.ZipFile(drive / 'data4.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for p in (fixture / 'data').iterdir():
            z.write(p, 'data4/' + p.name)
    (drive / 'opponents').mkdir()
    for name in ('vit', 'v4df', 'v2f', 'v4f'):
        shutil.copyfile(fixture / 'tile_vit/main.py', drive / 'opponents' / (name + '_main.py'))
    nb = json.loads((HERE / 'sub67_worker_vit_colab.ipynb').read_text(encoding='utf-8'))
    sources = {i: ''.join(c['source']) for i, c in enumerate(nb['cells']) if c['cell_type'] == 'code'}
    ns = dict(sys=sys, display=lambda value: None)
    exec(compile(sources[2], 'configuration', 'exec'), ns)
    ns.update(DRIVE_INPUT=str(drive), LOCAL=str(work / 'local'), RUN_TAG='SYNTHETIC_SMOKE_ONLY',
              QUICK=True, EPOCHS=1, BATCH_TURNS=4, WORKERS=1, DEV_SEEDS=1, HOLDOUT_SEEDS=2)
    for i in (5, 6, 8):
        exec(compile(sources[i], f'notebook_cell_{i}', 'exec'), ns)
    torch, x, d = ns['torch'], ns['X'], ns['D']
    torch.set_num_threads(1)
    probe = x.Model(ns['CONFIGS']['worker_vit'], d.NG).cuda().train()
    observed = []
    hook = probe.trunk.tin.register_forward_hook(lambda m, args, output: observed.append(
        dict(enabled=torch.is_autocast_enabled('cuda'), dtype=str(output.dtype))))
    x.run_batch(probe, d, torch.tensor([d.train_games[0][0]], device='cuda'), 1, True)
    hook.remove(); del probe
    assert observed and observed[0]['enabled'] and observed[0]['dtype'] in ('torch.bfloat16', 'torch.float16')
    import matplotlib
    matplotlib.use('Agg')
    for i in (10, 11, 13):
        exec(compile(sources[i], f'notebook_cell_{i}', 'exec'), ns)

    def synthetic_run(path, candidates, opponents, seeds, workers):
        if Path(path).exists():
            return
        with open(path, 'w') as f:
            for i, arm in enumerate(candidates):
                for opp in opponents:
                    for seed in seeds:
                        for seat in (0, 1):
                            row = dict(arm=arm, opp=opp, seed=seed, seat=seat, valid=True,
                                       me=100 + 10 * i, them=100, ms_max=1, SYNTHETIC_SMOKE_ONLY=True)
                            f.write(json.dumps(row) + '\n')

    ns['G'].run = synthetic_run
    for i in (15, 17):
        exec(compile(sources[i], f'notebook_cell_{i}', 'exec'), ns)
    colab = types.ModuleType('google.colab')
    downloads = []
    colab.files = types.SimpleNamespace(download=downloads.append)
    sys.modules['google.colab'] = colab
    exec(compile(sources[18], 'notebook_download', 'exec'), ns)
    assert downloads and Path(downloads[0]).exists()
    report = dict(amp=observed, trained_arms=list(ns['RESULTS']), parity=ns['PARITY'],
                  report_archive=downloads[0],
                  status='CUDA tiny training and notebook orchestration passed; game rows synthetic, no strength evidence')
    (work / 'report.json').write_text(json.dumps(report, indent=2))
    print('PASS NOTEBOOK CUDA SMOKE:', work / 'report.json')


if __name__ == '__main__':
    main()
