"""Builds s67_seqbc_colab.ipynb from s67tx.py (the module is embedded with %%writefile).

    python experiments/sub67_seqbc/build_notebook.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cells = []


def md(s):
    cells.append(dict(cell_type='markdown', metadata={}, source=s.strip('\n').splitlines(True)))


def code(s):
    cells.append(dict(cell_type='code', metadata={}, execution_count=None, outputs=[],
                      source=s.strip('\n').splitlines(True)))


md(r'''
# Sub 67 sequence BC: CNN vs Transformer on v4 data (data4)

Same demos (data4 = top-20 teams, 4,890 seat-games; DSM is style 0), same features (`feat.py`), same action heads, and the same hold-out (`ep % 20 == 0`) as `tools/train.py`. Only the policy architecture changes:

| arm | trunk | a<sub>t-1</sub> | history | question it answers |
|---|---|---|---|---|
| `cnn` | CNN 160×8 | – | 1 turn | reproduces v4 (the control) |
| `cnn_prev` | CNN | ✓ | 1 turn | is the previous action alone enough? |
| `vit` | transformer over 100 tile tokens | – | 1 turn | does a transformer beat the CNN per turn? |
| `gru64` | CNN | ✓ | GRU, 64 turns | recurrent history |
| `tf64` / `tf128` | CNN | ✓ | causal transformer, 64 / 128 turns | transformer history (the proposal) |
| `tf64_chunk` | CNN | ✓ | causal TF 64 + ACT-style market loss t+1..t+7 | action chunking |
| `vit_tf64` | ViT | ✓ | causal TF 64 | full transformer |

`cnn_prev` separates "sees a<sub>t-1</sub>" from "sees a long history", so a win for `tf64` over `cnn` isn't only the previous-action feature. Temporal arms train on full 64/128-turn chunks. Evaluation reproduces the agent's sliding window.

Two scores per arm:
1. **Teacher-forced** held-out metrics, the same as `train.py` (v4 reference at 12 epochs: lu 0.3207, lm 0.1163, uacc 0.8872, mnz 0.5266, mturn 0.6367).
2. **Closed-loop** games vs the built `v4f` (and `v2f`) agents over fresh seeds × both seats. **This is the score that decides.** Token accuracy and closed-loop money have disagreed before (v4f matched v2f on held-out metrics but still lost 9/24 to it).

### Upload to Google Drive (folder `MyDrive/kagg_s67/`)
```
kagg_s67/
  data4.zip                 # zip of submissions/submission_67/data4 (the folder itself, 440 MB), or the data4/ folder
  src/feat.py  src/net.py  src/agent.py            # submissions/submission_67/src
  opponents/v4f_main.py     # submissions/submission_67/build/v4f/main.py
  opponents/v2f_main.py     # submissions/submission_67/build/v2f/main.py  (optional)
  opponents/v4df_main.py    # submissions/submission_67/build/v4df/main.py (ladder best, 2793)
```
Zipping on Windows: `Compress-Archive submissions\submission_67\data4 data4.zip`. A zip is much faster to copy than 4,895 separate files through the Drive mount.

Runtime: pick the RTX PRO 6000 (96 GB) GPU. Everything lives on the GPU (about 9 GB). Checkpoints and results go to `kagg_s67/runs/` every epoch. After a disconnect, re-run all cells: finished arms are skipped and unfinished ones resume from their last epoch.
''')

code(r'''
!nvidia-smi --query-gpu=name,memory.total --format=csv
from google.colab import drive
drive.mount('/content/drive')
''')

code(r'''
# ---- config ----
DRIVE = '/content/drive/MyDrive/kagg_s67'
LOCAL = '/content/s67'
RUNS = DRIVE + '/runs'            # checkpoints / results persist on Drive

QUICK = False                     # True: 5% of games, 1 epoch -> end-to-end check in a few minutes
EPOCHS = 12                       # v4 used 12
BATCH_TURNS = 1024                # turns per step (temporal arms: 1024 // L chunks of L turns)
# in order; finished arms (runs/<arm>.json) are skipped. *_d = v4df recipe: fine-tune <arm> on DSM rows (style 0)
ARMS_TO_RUN = ['cnn', 'vit', 'vit_tf64', 'cnn_d', 'vit_d', 'vit_tf64_d']

# closed-loop gauntlet (opponents = every kagg_s67/opponents/*_main.py; v4df is the ladder best)
GAUNTLET_ARMS = ['vit_d', 'vit', 'cnn_d', 'vit_tf64_d']
GAUNTLET_SEEDS = 12               # x 2 seats x each opponent
SEED_BASE = 910001
if QUICK:
    EPOCHS, RUNS, GAUNTLET_SEEDS = 1, DRIVE + '/runs_quick', 2
''')

code(r'''
import os, shutil, subprocess, glob
os.makedirs(LOCAL, exist_ok=True)
if not os.path.exists(LOCAL + '/data4/index.jsonl'):
    if os.path.exists(DRIVE + '/data4.zip'):
        shutil.copy(DRIVE + '/data4.zip', LOCAL + '/data4.zip')
        subprocess.run(['unzip', '-q', '-o', LOCAL + '/data4.zip', '-d', LOCAL], check=True)
        if not os.path.exists(LOCAL + '/data4/index.jsonl'):          # zip made from inside the folder
            hits = glob.glob(LOCAL + '/**/index.jsonl', recursive=True)
            assert hits, 'index.jsonl not found in data4.zip'
            if os.path.dirname(hits[0]) != LOCAL + '/data4':
                os.makedirs(LOCAL + '/data4', exist_ok=True)
                for f in glob.glob(os.path.dirname(hits[0]) + '/*'):
                    shutil.move(f, LOCAL + '/data4/')
    else:
        shutil.copytree(DRIVE + '/data4', LOCAL + '/data4')
shutil.copytree(DRIVE + '/src', LOCAL + '/src', dirs_exist_ok=True)
opps = {os.path.basename(p)[:-len('_main.py')]: p for p in sorted(glob.glob(DRIVE + '/opponents/*_main.py'))}
for k, p in opps.items():
    shutil.copy(p, LOCAL + '/' + os.path.basename(p))
OPPONENTS = {k: LOCAL + '/' + os.path.basename(p) for k, p in opps.items()}
print(len(glob.glob(LOCAL + '/data4/*.npz')), 'npz files;', 'opponents:', list(OPPONENTS))
os.environ['S67_SRC'] = LOCAL + '/src'
''')

code(r'''
!pip -q install -U kaggle-environments
''')

md('### Experiment module (source of truth: `experiments/sub67_seqbc/s67tx.py`)')

code('%%writefile /content/s67/s67tx.py\n' + open(os.path.join(HERE, 's67tx.py')).read())

code(r'''
import sys, json, importlib
sys.path.insert(0, LOCAL)
import torch
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
torch.backends.cudnn.benchmark = True
import s67tx as X
importlib.reload(X)
D = X.Data(LOCAL + '/data4', dev='cuda', frac=0.05 if QUICK else 1.0)
print(torch.cuda.memory_allocated() / 2**30, 'GB on GPU')
''')

md('''
### Train
Each arm prints turns/s after 500 steps. v4 took about 590 s per epoch at batch 512 in fp32 on the home GPU; here it is bf16 with batch 1024. Results land in `runs/<arm>.json`, and the policy in `runs/<arm>.pt`.
''')

code(r'''
import pandas as pd
RESULTS, D_DSM = {}, None
for name in ARMS_TO_RUN:
    c = X.ARMS[name]
    if c.get('styles') and D_DSM is None and not os.path.exists(f'{RUNS}/{name}.json'):
        D_DSM = X.Data(LOCAL + '/data4', dev='cuda', styles=set(c['styles']), frac=0.05 if QUICK else 1.0)
    RESULTS[name] = X.train_arm(D_DSM if c.get('styles') else D, name, c, RUNS, epochs=EPOCHS, batch_turns=BATCH_TURNS)
    torch.cuda.empty_cache()
''')

code(r'''
import glob, json
import pandas as pd
import matplotlib.pyplot as plt
res = {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(RUNS + '/*.json')) if not p.endswith('gauntlet.json')}
V4 = dict(lu=0.3207, lm=0.1163, uacc=0.8872, macc=0.9691, mnz=0.5266, mturn=0.6367)
tab = pd.DataFrame({k: dict(r['final'], params_M=r['params'] / 1e6, L=r['cfg']['L'], epochs=len(r['hist'])) for k, r in res.items()}).T
dsm = tab.index.str.endswith('_d')
tab = pd.concat([tab[~dsm], pd.DataFrame([V4], index=['v4 (reference log)'])])
display(tab.sort_values('lu').style.format('{:.4f}', subset=list(V4)))
if dsm.any():      # fine-tuned arms: held-out = DSM games only, so compared among themselves (cnn_d ~ v4df)
    ft = pd.DataFrame({k: dict(r['final'], epochs=len(r['hist'])) for k, r in res.items() if k.endswith('_d')}).T
    display(ft.sort_values('lu').style.format('{:.4f}', subset=list(V4)).set_caption('DSM fine-tunes (DSM hold-out)'))

fig, ax = plt.subplots(1, 3, figsize=(16, 4))
for k, r in res.items():
    h = pd.DataFrame(r['hist'])
    for a, m in zip(ax, ['lu', 'uacc', 'mnz']):
        a.plot(h['epoch'], h[m], marker='o', label=k)
for a, m in zip(ax, ['lu', 'uacc', 'mnz']):
    a.axhline(V4[m], color='k', ls='--', lw=1, label='v4'); a.set_title('held-out ' + m); a.set_xlabel('epoch')
ax[0].legend(fontsize=8)
plt.tight_layout(); plt.show()
''')

md('''
### Closed-loop gauntlet
Each arm plays the built opponents (`v4f`, `v2f`) on fresh seeds in both seats, using CPU worker processes (torch, 1 thread each). Decoding matches `src/agent.py`: legal-op mask, calibrated market thresholds, same-turn SELL clamp, and the last-day dump. Rows append to `runs/gauntlet.jsonl`, and finished games are skipped on re-run.

In a mirror of equal agents, most seat-swapped pairs end with identical money, so count **worlds** (seeds), not games, when reading the ±.
''')

code(r'''
import multiprocessing as mp, json, os, time
GA = RUNS + '/gauntlet.jsonl'
done = set()
if os.path.exists(GA):
    for l in open(GA):
        r = json.loads(l)
        if 'error' not in r:
            done.add((r['arm'], r['opp'], r['seed'], r['seat']))
arms = [a for a in GAUNTLET_ARMS if os.path.exists(f'{RUNS}/{a}.pt')]
seeds = [SEED_BASE + 104729 * i for i in range(GAUNTLET_SEEDS)]
jobs = [(a, f'{RUNS}/{a}.pt', o, p, s, seat) for a in arms for o, p in OPPONENTS.items() for s in seeds for seat in (0, 1)
        if (a, o, s, seat) not in done]
nproc = max(1, min(len(jobs), (os.cpu_count() or 2) - 1, 32))
print(len(jobs), 'games to play on', nproc, 'processes')
t0 = time.time()
if jobs:
    with mp.get_context('spawn').Pool(nproc) as pool, open(GA, 'a') as f:
        for i, r in enumerate(pool.imap_unordered(X.play, jobs)):
            f.write(json.dumps(r) + '\n'); f.flush()
            if 'error' in r:
                print('ERROR', r['arm'], r['opp'], r['seed'], r['seat'], r['error'][-400:])
            elif (i + 1) % 10 == 0 or i + 1 == len(jobs):
                print(f'{i + 1}/{len(jobs)} games  {time.time() - t0:.0f}s', flush=True)
''')

code(r'''
import numpy as np, pandas as pd, json
rows = [json.loads(l) for l in open(RUNS + '/gauntlet.jsonl')]
rows = [r for r in rows if 'error' not in r]
g = pd.DataFrame(rows)
g['margin'] = g['me'] - g['them']
g['win'] = (g['margin'] > 0).astype(float) + 0.5 * (g['margin'] == 0)
out = []
for (a, o), d in g.groupby(['arm', 'opp']):
    w = d.groupby('seed')['margin'].mean()           # per world (both seats averaged)
    out.append(dict(arm=a, opp=o, games=len(d), wins=d['win'].sum(), win_pct=100 * d['win'].mean(),
                    margin=d['margin'].mean(), se_world=w.std(ddof=1) / np.sqrt(len(w)) if len(w) > 1 else np.nan,
                    own=d['me'].mean(), agent_errors=d['errors'].sum()))
summary = pd.DataFrame(out).sort_values(['opp', 'margin'], ascending=[True, False])
display(summary.style.format({'win_pct': '{:.0f}', 'margin': '{:+,.0f}', 'se_world': '{:,.0f}', 'own': '{:,.0f}'}))
summary.to_csv(RUNS + '/gauntlet_summary.csv', index=False)

# paired vs the CNN control (cnn_d = the v4df recipe, else cnn): same opponent, seed and seat
BASE = next((b for b in ('cnn_d', 'cnn') if b in set(g['arm'])), None)
if BASE:
    base = g[g.arm == BASE].set_index(['opp', 'seed', 'seat'])['margin']
    pr = []
    for a, d in g[g.arm != BASE].groupby('arm'):
        dd = (d.set_index(['opp', 'seed', 'seat'])['margin'] - base).dropna()
        w = dd.groupby(level=['opp', 'seed']).mean()
        pr.append(dict(arm=a, paired_games=len(dd), delta_vs_base=dd.mean(), se_world=w.std(ddof=1) / np.sqrt(len(w))))
    print('paired vs', BASE)
    display(pd.DataFrame(pr).sort_values('delta_vs_base', ascending=False)
            .style.format({'delta_vs_base': '{:+,.0f}', 'se_world': '{:,.0f}'}))
''')

md('''
### Reading the result / next steps
- **The `cnn` control must land near v4**: held-out lu ≈ 0.32, and roughly even vs `v4f` in closed loop. If it doesn't, the pipeline is off, so fix that before reading the other arms.
- A history arm counts only if it beats both `cnn` **and** `cnn_prev` in closed loop by more than the per-world ±. Held-out lu alone doesn't decide.
- If a temporal arm wins, confirm it on a larger seed block (set `GAUNTLET_SEEDS = 48` and a new `SEED_BASE`), then port it to numpy for Kaggle, as `src/net.py` did for the CNN. The agent state is the last L turn summaries, which is cheap at inference: one trunk pass plus an L ≤ 128 token causal pass per turn.
- Download `runs/` (the `*.pt` files hold cfg, tau and weights) to bring the winner home.
''')

nb = dict(cells=cells, metadata=dict(accelerator='GPU', colab=dict(provenance=[], gpuType='RTX_PRO_6000'),
                                     kernelspec=dict(display_name='Python 3', name='python3'),
                                     language_info=dict(name='python')),
          nbformat=4, nbformat_minor=0)
path = os.path.join(HERE, 's67_seqbc_colab.ipynb')
json.dump(nb, open(path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote', path, len(cells), 'cells')
