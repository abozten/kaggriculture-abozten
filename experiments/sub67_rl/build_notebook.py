"""Build the Colab RL notebook and its bundle.

    python experiments/sub67_rl/build_notebook.py

Writes experiments/sub67_rl/sub67_rl_colab.ipynb and sub67_rl_bundle.zip (code + worker_hybrid.pt + the whyb / vit2
packages). Upload the zip to MyDrive/kagg_s67/ and open the notebook on the 48-core / RTX PRO 6000 runtime.
"""
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EBC = ROOT / 'experiments' / 'sub67_entitybc'
S67 = ROOT / 'submissions' / 'submission_67'
BUNDLE = {
    'rlhead.py': HERE / 'rlhead.py',
    'entity_bc.py': EBC / 'entity_bc.py',
    'base_bc.py': EBC / 'base_bc.py',
    'np_policy.py': EBC / 'np_policy.py',
    'src/feat.py': EBC / 'src' / 'feat.py',
    'src/agent.py': EBC / 'src' / 'agent.py',
    'src/net.py': EBC / 'src' / 'net.py',
    'fastsim.py': ROOT / 'fastsim.py',
    'init/worker_hybrid.pt': EBC / 'worker_tokens' / '1bd911a1879498de' / 'worker_hybrid.pt',
    'opponents/whyb_main.py': S67 / 'build' / 'whyb' / 'main.py',
    'opponents/vit2_main.py': S67 / 'build' / 'vit2' / 'main.py',
}
cells = []


def md(text):
    cells.append(dict(cell_type='markdown', metadata={}, source=text.strip().splitlines(True)))


def code(text):
    cells.append(dict(cell_type='code', metadata={}, execution_count=None, outputs=[], source=text.strip().splitlines(True)))


md('''# Sub 67: head-only PPO on worker_hybrid

On-policy RL in closed loop on the exact game engine. The learner is worker_hybrid itself: frozen transformer trunk,
trainable unit and market heads, KL to the BC heads, groups of K games on the same seed (common random numbers) with
a leave-one-out reward-to-go margin baseline. The deterministic policy is exported as an ordinary package.

Upload `sub67_rl_bundle.zip` to `MyDrive/kagg_s67/`. Runtime: the 48-core CPU + RTX PRO 6000 machine.
Cells: setup, parity gate (must be 8/8), training (background process, checkpoints on Drive, resumable),
live log, paired evaluation vs the starting policy, export.

Optional: set `LATEST_RUN` to the `runs_entitybc/latest_v1/<hash>` folder of the latest-agents run to start from its
`worker_hybrid` (or `_ft`) model and to add its packages to the opponent pool.
''')
code('''import subprocess, os, sys
print(subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv'], capture_output=True, text=True).stdout)
print('CPUs:', os.cpu_count())
from google.colab import drive
drive.mount('/content/drive')''')
code('''# Configuration
DRIVE = '/content/drive/MyDrive/kagg_s67'
BUNDLE = DRIVE + '/sub67_rl_bundle.zip'
LOCAL = '/content/rl'
RUN_TAG = 'rlhead_v1'
HOURS = 3.0                      # training wall clock; checkpoints every iteration, resumable
WORKERS = None                   # default: CPUs - 4 (server + slack)
THREADS = 6                      # concurrent games per worker process (they block on the GPU server)
LATEST_RUN = None                # e.g. DRIVE + '/runs_entitybc/latest_v1/<hash>'
LATEST_INIT = 'worker_hybrid_ft' # which latest-run model to start from when LATEST_RUN is set (.pt name)
OPP_WEIGHTS = {'whyb': 1.0, 'vit2': 0.5}   # latest-run packages join with weight 1.0 each
EVAL_SEEDS = 32
# PPO knobs (env RL_*; defaults in rlhead.CFG)
# local smoke (2026-09-30): these give ~115 unit / ~27 gate deviations from the deterministic policy per game
RL = dict(RL_K=4, RL_GROUPS=48, RL_P_ACT=0.75, RL_TEMP=0.5, RL_BETA=6.0, RL_BAND=1.0, RL_LR=1e-4, RL_KL=0.05)
''')
code('''subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'kaggle-environments==1.32.7', 'threadpoolctl'])
import zipfile, shutil, glob, json, time
from pathlib import Path
if Path(LOCAL).exists():
    shutil.rmtree(LOCAL)
with zipfile.ZipFile(BUNDLE) as z:
    z.extractall(LOCAL)
INIT = LOCAL + '/init/worker_hybrid.pt'
OPPS = {n: f'{LOCAL}/opponents/{n}_main.py' for n in OPP_WEIGHTS}
if LATEST_RUN:
    for p in sorted(glob.glob(LATEST_RUN + '/packages/*/main.py')):
        name = 'latest_' + Path(p).parent.name
        OPPS[name] = p; OPP_WEIGHTS[name] = 1.0
    INIT = f'{LATEST_RUN}/{LATEST_INIT}.pt'
    assert Path(INIT).is_file(), INIT
SELF_PKG = f'{LATEST_RUN}/packages/{LATEST_INIT}/main.py' if LATEST_RUN else OPPS['whyb']
RUN = f'{DRIVE}/runs_rl/{RUN_TAG}'
os.makedirs(RUN, exist_ok=True)
WORKERS = WORKERS or max(1, os.cpu_count() - 4)
ENV = dict(os.environ, **{k: str(v) for k, v in RL.items()}, PYTHONUNBUFFERED='1')
opp_args = sum([['--opp', f'{n}={p}:{OPP_WEIGHTS[n]}'] for n, p in OPPS.items()], [])
print('init', INIT, '\\nopponents', OPP_WEIGHTS, '\\nrun', RUN, '\\nworkers', WORKERS, 'x', THREADS)
''')
md('''**Parity gate.** The RL decoder in deterministic mode must reproduce the packaged build of the starting model
exactly (same seeds, seats, opponent). Anything but 8/8 means the learner is not the policy being exported: stop.''')
code('''r = subprocess.run([sys.executable, 'rlhead.py', 'parity', '--init', INIT, '--opp', f'self={SELF_PKG}',
                    '--opp', f'vit2={OPPS["vit2"]}', '--games', '8', '--workers', '16', '--threads', '2'],
                   cwd=LOCAL, env=ENV, capture_output=True, text=True)
print('\\n'.join(l for l in r.stdout.splitlines() if 'OK' in l or 'DIFF' in l or 'parity' in l))
assert 'parity 8/8' in r.stdout, r.stderr[-3000:]
''')
md('''**Training** runs as a background process so the notebook stays responsive; re-running this cell after a
disconnect resumes from `RUN/latest.pt`. The next cell tails the log.''')
code('''log = open(RUN + '/stdout.log', 'a')
TRAIN = subprocess.Popen([sys.executable, 'rlhead.py', 'train', RUN, '--init', INIT, *opp_args,
                          '--hours', str(HOURS), '--workers', str(WORKERS), '--threads', str(THREADS)],
                         cwd=LOCAL, env=ENV, stdout=log, stderr=subprocess.STDOUT)
print('started pid', TRAIN.pid)
''')
code('''# Live progress (re-run any time). margin/win are for the sampling policy; judge by the paired eval below.
from IPython.display import clear_output
while TRAIN.poll() is None:
    clear_output(wait=True)
    lines = Path(RUN + '/train.log').read_text().splitlines() if Path(RUN + '/train.log').exists() else []
    print('\\n'.join(lines[-25:]))
    time.sleep(60)
print('training exited with', TRAIN.returncode)
print('\\n'.join(Path(RUN + '/train.log').read_text().splitlines()[-10:]))
''')
md('''**Paired evaluation**: the deterministic policy (a checkpoint) against the starting policy on the same fixed seeds,
both seats, every opponent. `delta` is the mean per-seed margin change with a bootstrap 95% interval. Checkpoints are
saved every 10 iterations (`itNNNN.pt`) and every iteration (`latest.pt`).''')
code('''CKPT = RUN + '/latest.pt'
r = subprocess.run([sys.executable, 'rlhead.py', 'eval', RUN, '--ckpt', CKPT, '--init', INIT, *opp_args,
                    '--seeds', str(EVAL_SEEDS), '--workers', str(WORKERS), '--threads', str(THREADS)],
                   cwd=LOCAL, env=ENV, capture_output=True, text=True)
print(r.stdout[-4000:] or r.stderr[-4000:])
''')
code('''# Export the evaluated checkpoint as a self-contained package and download it
OUT = f'{RUN}/packages/{Path(CKPT).stem}/main.py'
os.makedirs(Path(OUT).parent, exist_ok=True)
r = subprocess.run([sys.executable, 'rlhead.py', 'export', CKPT, OUT, '--init', INIT], cwd=LOCAL, env=ENV,
                   capture_output=True, text=True)
print(r.stdout[-2000:], r.stderr[-2000:])
report = f'{RUN}/rl_results.zip'
with zipfile.ZipFile(report, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in Path(RUN).glob('*'):
        if p.suffix in ('.json', '.jsonl', '.log'):
            z.write(p, p.name)
    z.write(OUT, f'packages/{Path(CKPT).stem}/main.py')
    z.write(CKPT, Path(CKPT).name)
from google.colab import files
files.download(report)
''')

nb = dict(cells=cells, metadata=dict(accelerator='GPU', colab=dict(provenance=[]),
                                   kernelspec=dict(display_name='Python 3', name='python3'),
                                   language_info=dict(name='python')), nbformat=4, nbformat_minor=0)
path = HERE / 'sub67_rl_colab.ipynb'
path.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding='utf-8')
bundle = HERE / 'sub67_rl_bundle.zip'
with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as z:
    for arc, src in BUNDLE.items():
        z.write(src, arc)
print('built', path, len(cells), 'cells;', bundle, round(bundle.stat().st_size / 2 ** 20, 1), 'MB')
