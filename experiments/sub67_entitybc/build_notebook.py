"""Generate the self-contained Colab notebook and a small source bundle."""
import hashlib
import json
from pathlib import Path
import sys
import textwrap
import zipfile

HERE = Path(__file__).resolve().parent
cells = []
# `python build_notebook.py latest`: worker_hybrid (+ fine-tune of the live whyb) on data6_latest.zip
# (experiments/sub67_latestbc/make_latest.py), which carries its own opponents/ and init/. Games are off:
# evaluate the exported packages locally with submissions/submission_67/tools/bgauntlet.py.
LATEST = len(sys.argv) > 1 and sys.argv[1] == 'latest'


def md(text):
    cells.append(dict(cell_type='markdown', metadata={}, source=text.strip().splitlines(True)))


def guarded(text):
    """notebook cell that runs only when RUN_GAMES is set"""
    return "if not RUN_GAMES:\n    print('Games skipped (RUN_GAMES=False)')\nelse:\n" + textwrap.indent(text.strip(), '    ')


def code(text, hidden=False):
    cells.append(dict(cell_type='code', metadata={'cellView': 'form'} if hidden else {},
                      execution_count=None, outputs=[], source=text.strip().splitlines(True)))


if LATEST:
    md('''# Sub 67: worker_hybrid on the latest agents (data6_latest)

Upload `submissions/submission_67/data6_latest.zip` to `MyDrive/kagg_s67/`. It contains the data, the
whyb / vit2 opponent packages and the live worker_hybrid checkpoint for the fine-tune arm.
Select an **A100 and high RAM**, then Run all. Two arms: `worker_hybrid` from scratch (12 epochs) and
`worker_hybrid_ft` (the live worker_hybrid, 4 more epochs at lr / 4). Each is exported to play the DSM slot
(style 0 = DSM's current submissions) and the M & M & P & Q slot (style 1), each with its own calibration.
Games are skipped here: download `review_results.zip` and run the fast local gauntlet.
''')
md('''# Sub 67: worker-token and hybrid ViT sweep

Five matched behavioral-cloning arms: tile-only ViT, worker-token ViT, CNN-stem tile ViT,
CNN-stem worker ViT, and a smaller worker ViT. The original frozen ViT package is an additional reference.
All arms use the same data snapshot, loss, training schedule and target-style calibration.
Workers still choose actions in parallel; autoregressive coordination and temporal history are separate future experiments.

Reuse the existing Drive folder `MyDrive/kagg_s67/`: it must contain `data4.zip` and
`opponents/{vit,v4df,v2f,v4f}_main.py`. The notebook embeds its own frozen source;
you do not need to replace the existing `src/`, models, or notebooks.

Select an **A100 or larger GPU and high system RAM**, mount Drive, then Run all.
The default is the full 12-epoch, five-arm sweep. It can take many hours and may span sessions;
measured throughput and ETA appear during training. Checkpoints persist after every epoch.
`QUICK=True` uses tiny models and a small data slice for plumbing checks only.

Completed arms/games are skipped on resume. Changed data, code, batch size or training configuration
cannot silently reuse old checkpoints. Pick a new `RUN_TAG` for a changed experiment.
Outputs are experimental and are never automatically promoted or submitted.
''')
code('''import subprocess
subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv'], check=True)
from google.colab import drive
drive.mount('/content/drive')''')
code('''# Configuration: edit before running setup.
DRIVE_INPUT = '/content/drive/MyDrive/kagg_s67'
LOCAL = '/content/s67_entitybc'
RUN_TAG = 'worker_hypotheses_v1'
QUICK = False
EPOCHS = 12
ARMS_TO_RUN = ['tile_vit', 'worker_vit', 'tile_hybrid', 'worker_hybrid', 'worker_small']
BATCH_TURNS = None      # auto: 768 on >=70 GB, 256 on >=35 GB, otherwise 64
HOST_GRID = None        # auto: CPU grid/globals below 70 GB GPU memory
WORKERS = 4            # CPU games; reduce if memory or runtime contention is high
DEV_SEEDS = 8           # both seats, every opponent
HOLDOUT_SEEDS = 16      # disjoint from training seeds and development
RUN_HOLDOUT = True      # automatically evaluate the development finalist, control and frozen reference
TARGET_STYLE = 0       # DSM; calibration/reporting both use this style
DATA_ZIP = 'data4.zip'
OPPONENT_NAMES = ['v4df', 'v2f', 'v4f', 'vit']   # from the archive's opponents/ if present, else DRIVE_INPUT/opponents
RUN_GAMES = True        # False: train + export only (evaluate the packages elsewhere)
PLAY_STYLES = [TARGET_STYLE]   # extra entries export additional packages playing that style slot
if QUICK:
    EPOCHS, DEV_SEEDS, HOLDOUT_SEEDS = 1, 1, 2
    RUN_TAG += '_quick'
''' + ("""
# latest-agents run (data6_latest.zip from experiments/sub67_latestbc/make_latest.py)
RUN_TAG = 'latest_v1' + ('_quick' if QUICK else '')
DATA_ZIP = 'data6_latest.zip'
ARMS_TO_RUN = ['worker_hybrid', 'worker_hybrid_ft']
OPPONENT_NAMES = ['whyb', 'vit2']
RUN_GAMES = False
PLAY_STYLES = [0, 1]    # DSM slot (current DSM), M & M & P & Q slot
""" if LATEST else ''))
code('''import sys
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q',
                       'kaggle-environments==1.32.7', 'threadpoolctl', 'pandas', 'matplotlib'])
''')

sources = {p: (HERE / p).read_text(encoding='utf-8') for p in
           ['base_bc.py', 'entity_bc.py', 'np_policy.py', 'evaluate.py',
            'src/feat.py', 'src/agent.py', 'src/net.py']}
md('''The following cell contains the complete experiment implementation. Both control and candidates
use corrected AMP, independently initialized transformer layers, and the same unchanged action decoder.
The hybrid stem adds two local 3x3 convolutions. The smaller arm uses width 128, four layers and four heads;
other arms use width 256, six layers and eight heads. Control worker-token parameters are allocated but unused
so the tile-only and worker arms start with identical shared parameter values.''')
code('''# Embedded source; generated from experiments/sub67_entitybc. No external repository checkout needed.
from pathlib import Path
import os
SOURCES = ''' + repr(sources) + '''
for relative, source in SOURCES.items():
    target = Path(LOCAL) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding='utf-8')
os.environ['S67_SRC'] = str(Path(LOCAL) / 'src')
os.environ['S67_NSTYLE'] = '32'
os.environ['S67_OPP_DETAIL'] = '0'
for name in ('entity_bc', 'base_bc', 'np_policy', 'evaluate', 'feat', 'net', 'agent'):
    sys.modules.pop(name, None)
sys.path.insert(0, os.environ['S67_SRC'])
sys.path.insert(0, LOCAL)
import entity_bc as X
import evaluate as G
''', hidden=True)
code('''import json, shutil, zipfile, hashlib, platform, importlib.metadata
import torch
assert torch.cuda.is_available(), 'Select a GPU runtime'
gpu_gb = torch.cuda.get_device_properties(0).total_memory / 2**30
BATCH_TURNS = BATCH_TURNS or (768 if gpu_gb >= 70 else 256 if gpu_gb >= 35 else 64)
HOST_GRID = (gpu_gb < 70) if HOST_GRID is None else HOST_GRID
if QUICK:
    BATCH_TURNS = min(BATCH_TURNS, 64)
torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
torch.backends.cudnn.benchmark = False

archive = Path(DRIVE_INPUT) / DATA_ZIP
assert archive.is_file(), f'Missing existing input: {archive}'
print(f'Fingerprinting {DATA_ZIP} (one sequential read from Drive)...', flush=True)
data_sha = X.digest(archive)
cache = Path(LOCAL) / 'data' / data_sha[:16]
marker = cache / 'verified_archive.json'
if not marker.exists():
    cache.mkdir(parents=True, exist_ok=True)
    local_zip = Path(LOCAL) / ('data4_' + data_sha[:16] + '.zip')
    if not local_zip.exists() or X.digest(local_zip) != data_sha:
        shutil.copyfile(archive, local_zip)
    assert X.digest(local_zip) == data_sha, 'Archive changed while copying; rerun setup'
    with zipfile.ZipFile(local_zip) as z:
        # Verify extraction destinations before extracting; zipfile checks member CRCs while reading.
        for member in z.infolist():
            (cache / member.filename).resolve().relative_to(cache.resolve())
        z.extractall(cache)
    X.atomic_json(marker, dict(sha256=data_sha))
assert json.loads(marker.read_text())['sha256'] == data_sha
indices = list(cache.rglob('index.jsonl'))
assert len(indices) == 1, f'Expected one dataset index, found {indices}'
DATA = str(indices[0].parent)
index = {}
for line in indices[0].read_text().splitlines():
    m = json.loads(line)
    if m['ok']:
        index[m['ep'], m['seat']] = m
actual_files = {p.name for p in Path(DATA).glob('*.npz')}
expected_files = {f'{ep}_{seat}.npz' for ep, seat in index}
assert actual_files == expected_files, 'Indexed NPZ files and archive contents disagree'
print('Snapshot:', data_sha[:16], len(index), 'seat-games,', len({m['style'] for m in index.values()}), 'styles')

OPPONENTS = {}
for name in OPPONENT_NAMES:
    source = cache / 'opponents' / (name + '_main.py')
    if not source.is_file():
        source = Path(DRIVE_INPUT) / 'opponents' / (name + '_main.py')
    assert source.is_file(), f'Missing existing opponent: {source}'
    target = Path(LOCAL) / 'opponents' / source.name
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(source, target)
    OPPONENTS[name] = str(target)

RUNS = str(Path(DRIVE_INPUT) / 'runs_entitybc' / RUN_TAG / data_sha[:16])
Path(RUNS).mkdir(parents=True, exist_ok=True)
CONFIGS = {name: dict(X.ARMS[name], style=TARGET_STYLE) for name in ARMS_TO_RUN}
assert 'tile_vit' in CONFIGS or not RUN_GAMES, 'Keep the matched control'
for name, c in CONFIGS.items():
    if name.endswith('_ft'):
        c['init'] = str(cache / 'init' / 'worker_hybrid.pt')
        assert Path(c['init']).is_file(), 'fine-tune arm needs init/worker_hybrid.pt in the archive'
if QUICK:
    CONFIGS = {name: dict(c, d=32 if name != 'worker_small' else 16, layers=1, heads=4)
               for name, c in CONFIGS.items()}
PROVENANCE = dict(dataset_sha256=data_sha,
                  sources={p: hashlib.sha256(s.encode()).hexdigest() for p, s in SOURCES.items()},
                  versions={k: importlib.metadata.version(k) for k in ('torch', 'numpy', 'kaggle-environments')},
                  python=platform.python_version(), quick=QUICK, target_style=TARGET_STYLE,
                  precision='bf16' if torch.cuda.is_bf16_supported() else 'fp16_gradscaler', tf32=False)
X.guard_manifest(Path(RUNS) / 'sweep.manifest.json', dict(provenance=PROVENANCE,
                  configs=CONFIGS, epochs=EPOCHS, batch=BATCH_TURNS, dev_seeds=DEV_SEEDS,
                  holdout_seeds=HOLDOUT_SEEDS, opponents={k: X.digest(v) for k, v in OPPONENTS.items()}))
print('Results:', RUNS, '\\nBatch:', BATCH_TURNS, 'host grid:', HOST_GRID,
      '\\nArms:', list(CONFIGS))
''')
md('''Training uses all styles on episodes where `ep % 20 != 0`. DSM calibration uses `ep % 40 == 0`;
DSM replay validation uses `ep % 40 == 20`. Both seats of an episode stay together.
No threshold is fitted on the reported validation set. The 32-style feature schema is fixed.
The large grid and globals stay in host RAM on smaller GPUs; select a high-RAM runtime.
''')
code('''D = X.Data(DATA, dev='cuda', target_style=TARGET_STYLE,
           frac=0.005 if QUICK else 1.0, threads=8, host_grid=HOST_GRID)
print('Allocated GPU memory:', round(torch.cuda.memory_allocated() / 2**30, 2), 'GB')
train_eps = {m['ep'] for m in D.metadata if m['ep'] % 20 != 0}
cal_eps = {m['ep'] for m in D.metadata if m['ep'] % 40 == 0}
val_eps = {m['ep'] for m in D.metadata if m['ep'] % 40 == 20}
assert not (train_eps & cal_eps or train_eps & val_eps or cal_eps & val_eps)
''')
md('''Training resumes from the last complete epoch. The first progress messages estimate remaining epoch time.
For a shorter pilot, reduce EPOCHS **and choose a fresh RUN_TAG before starting**. Changing a completed run's
schedule is intentionally rejected. QUICK results are only an end-to-end smoke check.''')
code('''RESULTS = {}
for name, cfg in CONFIGS.items():
    RESULTS[name] = X.train(D, name, cfg, RUNS, PROVENANCE, epochs=EPOCHS, batch=BATCH_TURNS)
    torch.cuda.empty_cache()
''')
code('''import pandas as pd
import matplotlib.pyplot as plt
display(pd.DataFrame({name: dict(r['final'], allocated_params_M=r['params'] / 1e6)
                      for name, r in RESULTS.items()}).T)
fig, axes = plt.subplots(1, 3, figsize=(15, 4))
for name, r in RESULTS.items():
    h = pd.DataFrame(r['hist'])
    for ax, metric in zip(axes, ('lu', 'uacc', 'mnz')):
        ax.plot(h.epoch + 1, h[metric], label=name)
        ax.set(xlabel='epoch', title='DSM validation: ' + metric)
axes[0].legend(fontsize=8)
plt.tight_layout()
plt.show()
''')
md('''Export each arm to a self-contained NumPy `main.py`. Check float32 PyTorch/NumPy logits and report
float16 packaging decision changes on sampled held-out turns. Actual game evaluation uses these exported packages;
it does not substitute a PyTorch policy. A parity check is necessary but cannot guarantee full-game equivalence.''')
code('''CANDIDATES, PARITY = {}, {}
for name in CONFIGS:
    pt = Path(RUNS) / (name + '.pt')
    PARITY[name] = X.parity(pt, D, count=8 if QUICK else 32)
    # Export into local storage for fast worker loading and persist an identical copy on Drive.
    path = X.export(pt, Path(LOCAL) / 'packages' / name / 'main.py')
    saved = Path(RUNS) / 'packages' / name / 'main.py'
    saved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, saved)
    CANDIDATES[name] = path
    print(name, PARITY[name], flush=True)
    for style in PLAY_STYLES:
        if style == TARGET_STYLE:
            continue
        variant = f'{name}_s{style}'
        cal = X.restyle(pt, D, style, Path(RUNS) / (variant + '.pt'), batch=BATCH_TURNS)
        vpath = X.export(Path(RUNS) / (variant + '.pt'), Path(LOCAL) / 'packages' / variant / 'main.py')
        saved = Path(RUNS) / 'packages' / variant / 'main.py'
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(vpath, saved)
        CANDIDATES[variant] = vpath
        print(variant, 'calibration', cal, flush=True)
X.atomic_json(Path(RUNS) / 'parity.json', PARITY)
if 'vit' in OPPONENTS:
    CANDIDATES['frozen_vit'] = OPPONENTS['vit']
# Release training tensors before CPU evaluation.
del D
import gc
gc.collect(); torch.cuda.empty_cache()
''')
md('''Development games use fresh seeds against all four frozen opponents in both seats. The frozen ViT is
also evaluated as a candidate reference. Agent and opponent exceptions, incomplete seasons, and missing callbacks
invalidate a row. Valid rows resume by candidate/opponent/seed/seat, and package hashes are checked on restart.
The one-second action budget is retained; CPU contention and real Kaggle hardware can still differ.

Uncertainty is bootstrapped over **seeds**. Both seats are averaged, and the pooled result clusters all opponents
sharing a seed. Incomplete pairs are excluded and marked incomplete. These are development comparisons, not promotion evidence.''')
code(guarded('''import pandas as pd
excluded = {int(m['seed']) for m in index.values()}
# Exclude the earlier sequence-BC development schedule as well.
excluded.update(910001 + 104729 * i for i in range(12))
dev_seeds = G.seed_list('development', DEV_SEEDS, excluded)
holdout_seeds = G.seed_list('holdout', HOLDOUT_SEEDS, excluded | set(dev_seeds))
assert not set(dev_seeds) & set(holdout_seeds)
workers = max(1, min(WORKERS, os.cpu_count() or 1))
DEV = str(Path(RUNS) / 'development.jsonl')
G.run(DEV, CANDIDATES, OPPONENTS, dev_seeds, workers)
dev_summary = G.summarize(DEV, expected_seeds=dev_seeds, expected_arms=CANDIDATES, expected_opps=OPPONENTS)
display(pd.DataFrame(dev_summary['marginal']))
display(pd.DataFrame(dev_summary['paired']))
'''))
md('''The next cell freezes the best complete experimental development arm by pooled paired margin.
It then tests that finalist, the matched control and frozen reference on disjoint holdout seeds. It does not
retune the architecture or thresholds from holdout results. If every experimental arm loses in development,
the selected least-bad arm is still explicitly experimental. There is no automatic promotion.''')
code(guarded('''eligible = dict(dev_summary, paired=[r for r in dev_summary['paired'] if r['arm'] in CONFIGS])
finalist = G.select_finalist(eligible)
selection = dict(finalist=finalist, baseline='tile_vit', development_sha256=X.digest(DEV),
                 packages={k: X.digest(v) for k, v in CANDIDATES.items()},
                 holdout_seeds=holdout_seeds, status='experimental_not_promoted')
X.guard_manifest(Path(RUNS) / 'selection.json', selection)
print('Frozen development finalist:', finalist)
if RUN_HOLDOUT:
    hold_candidates = {k: CANDIDATES[k] for k in ('tile_vit', finalist, 'frozen_vit')}
    HOLDOUT = str(Path(RUNS) / 'holdout.jsonl')
    G.run(HOLDOUT, hold_candidates, OPPONENTS, holdout_seeds, workers)
    hold_summary = G.summarize(HOLDOUT, expected_seeds=holdout_seeds,
                             expected_arms=hold_candidates, expected_opps=OPPONENTS)
    display(pd.DataFrame(hold_summary['marginal']))
    display(pd.DataFrame(hold_summary['paired']))
    print('Also comparing against the frozen reference:')
    frozen_comparison = G.summarize(HOLDOUT, baseline='frozen_vit', expected_seeds=holdout_seeds,
                                    expected_arms=hold_candidates, expected_opps=OPPONENTS)
    X.atomic_json(Path(RUNS) / 'holdout_vs_frozen.json', frozen_comparison)
    # Keep the default summary file based on tile_vit.
    X.atomic_json(Path(RUNS) / 'holdout.summary.json', hold_summary)
    display(pd.DataFrame(frozen_comparison['paired']))
else:
    print('Holdout disabled: development results only.')
'''))
code('''# Small downloadable report archive. Large training checkpoints remain on Drive.
report_zip = Path(RUNS) / 'review_results.zip'
with zipfile.ZipFile(report_zip, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in sorted(Path(RUNS).glob('*')):
        if p.suffix in ('.json', '.jsonl', '.log'):
            z.write(p, p.name)
    for p in sorted((Path(RUNS) / 'packages').glob('*/main.py')):
        z.write(p, f'packages/{p.parent.name}/main.py')
print('Reports:', report_zip)
print('Checkpoints and every package:', RUNS)
print('Status: experimental, not promoted. Inspect complete paired margins, intervals, failures and runtime before use.')
from google.colab import files
files.download(str(report_zip))
''')

nb = dict(cells=cells, metadata=dict(accelerator='GPU', colab=dict(provenance=[], gpuType='A100'),
                                   kernelspec=dict(display_name='Python 3', name='python3'),
                                   language_info=dict(name='python')), nbformat=4, nbformat_minor=0)
path = HERE / ('sub67_latest_colab.ipynb' if LATEST else 'sub67_worker_vit_colab.ipynb')
path.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding='utf-8')
bundle = HERE / ('sub67_latest_bundle.zip' if LATEST else 'sub67_worker_vit_bundle.zip')
names = list(sources) + ['build_notebook.py', path.name, 'README.md', 'VALIDATION.md', 'smoke_test.py', 'smoke_notebook.py']
with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as z:
    for name in names:
        if (HERE / name).exists():
            z.write(HERE / name, 'sub67_entitybc/' + name)
print('Built', path, len(cells), 'cells;', bundle.stat().st_size, 'bundle bytes')


if __name__ == '__main__':
    import nbformat
    nbformat.validate(nbformat.read(path, as_version=4))
