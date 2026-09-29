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
# Sub 67 ViT clone, round 2: refreshed data4 + M & M & P & Q fine-tune

Round 1 (`runs/`): the per-turn transformer trunk `vit` beat the CNN (held-out lu 0.273 vs 0.315; vs v4df 21/24, +$3.5k) and is live on the ladder (ref 56668818). A DSM fine-tune `vit_d` **hurt** it (vs v4df 9/24, −$0.6k), so single-team fine-tunes have to prove themselves in closed loop.

This round (`runs2/`):

| gauntlet label | model | plays as style | question |
|---|---|---|---|
| `vit` | round-1 vit (copied from `runs/vit.pt`) | 0 (DSM) | reference = the submitted agent |
| `vit@mmpq` | round-1 vit | 2 (MMPQ) | does the MMPQ style slot alone help? (no training) |
| `vit2` | vit retrained on the refreshed data4 (10,478 seat-games, pulled 2026-09-29) | 0 | does more data help? |
| `vit2@mmpq` | vit2 | 2 | |
| `vit2_m` | vit2 fine-tuned on MMPQ rows only (6 epochs, lr/4) | 2 | the fine-tune |

Opponents: `v4df` (ladder 2740), `v2f`, `v4f`, and `vit` (the live submission's built main.py). Paired deltas are vs `vit`.
Clears = beats `vit` paired vs v4df and vs the `vit` build by more than the per-world ±.

### Upload to Google Drive (folder `MyDrive/kagg_s67/`)
```
kagg_s67/
  data4.zip                 # REPLACE with experiments/sub67_seqbc/kagg_s67/data4.zip (refreshed: 10,478 seat-games, 964 MB)
  src/                      # unchanged
  opponents/vit_main.py     # NEW: experiments/sub67_seqbc/kagg_s67/opponents/vit_main.py (the submitted build)
  opponents/v4df_main.py  v2f_main.py  v4f_main.py   # unchanged
  runs/vit.pt               # already there from round 1
```
The setup cell re-unzips if the VM still holds the old 4,895-file copy, and stops if Drive still has the old zip.

Runtime: RTX PRO 6000 (96 GB). Everything lives on the GPU. After a disconnect, re-run all cells: finished arms are skipped, unfinished ones resume from their last epoch, and finished games are skipped.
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
RUNS = DRIVE + '/runs2'           # checkpoints / results persist on Drive (runs2: refreshed data4, clean gauntlet)
REF_RUNS = DRIVE + '/runs'        # first sweep: its vit.pt (= the submitted s67_vit, ref 56668818) is the reference arm

QUICK = False                     # True: 5% of games, 1 epoch -> end-to-end check in a few minutes
EPOCHS = 12                       # v4 used 12
BATCH_TURNS = 1024                # turns per step (temporal arms: 1024 // L chunks of L turns)
# in order; finished arms (runs2/<arm>.json) are skipped.
# vit2 = vit on the refreshed data4 (7,597 seat-games); vit2_m = fine-tune vit2 on M & M & P & Q rows (style 2, #1)
ARMS_TO_RUN = ['vit2', 'vit2_m']

# closed-loop gauntlet (opponents = every kagg_s67/opponents/*_main.py: v4df, v2f, v4f, vit = the live submission)
# (label, arm .pt, style slot the clone plays as): 0 = DSM, 2 = M & M & P & Q
GAUNTLET_ARMS = [('vit', 'vit', 0), ('vit@mmpq', 'vit', 2),
                 ('vit2', 'vit2', 0), ('vit2@mmpq', 'vit2', 2), ('vit2_m', 'vit2_m', 2)]
BASE_ARM = 'vit'                  # paired deltas are vs this label (the submitted model)
GAUNTLET_SEEDS = 12               # x 2 seats x each opponent
SEED_BASE = 910001
if QUICK:
    EPOCHS, RUNS, GAUNTLET_SEEDS = 1, DRIVE + '/runs_quick', 2
''')

code(r'''
import os, shutil, subprocess, glob
os.makedirs(LOCAL, exist_ok=True)
if len(glob.glob(LOCAL + '/data4/*.npz')) < 10000:                 # missing, or an older (4,895 / 7,600-file) copy
    shutil.rmtree(LOCAL + '/data4', ignore_errors=True)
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
assert len(glob.glob(LOCAL + '/data4/*.npz')) >= 10000, 'Drive data4.zip is an old one: upload the refreshed zip'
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
os.makedirs(RUNS, exist_ok=True)
if os.path.exists(REF_RUNS + '/vit.pt') and not os.path.exists(RUNS + '/vit.pt'):
    shutil.copy(REF_RUNS + '/vit.pt', RUNS + '/vit.pt')          # reference arm for the gauntlet
RESULTS, SUB = {}, {}             # SUB: style-filtered Data per style set (fine-tunes)
for name in ARMS_TO_RUN:
    c = X.ARMS[name]
    key = tuple(sorted(c.get('styles') or ()))
    if key and key not in SUB and not os.path.exists(f'{RUNS}/{name}.json'):
        SUB[key] = X.Data(LOCAL + '/data4', dev='cuda', styles=set(key), frac=0.05 if QUICK else 1.0)
        print(name, 'fine-tune rows: styles', key, len(SUB[key].train_games), 'train games')
    RESULTS[name] = X.train_arm(SUB[key] if key else D, name, c, RUNS, epochs=EPOCHS, batch_turns=BATCH_TURNS)
    torch.cuda.empty_cache()
''')

code(r'''
import glob, json
import pandas as pd
import matplotlib.pyplot as plt
res = {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(RUNS + '/*.json'))}
V4 = dict(lu=0.3207, lm=0.1163, uacc=0.8872, macc=0.9691, mnz=0.5266, mturn=0.6367)
tab = pd.DataFrame({k: dict(r['final'], params_M=r['params'] / 1e6, L=r['cfg']['L'], epochs=len(r['hist'])) for k, r in res.items()}).T
dsm = tab.index.map(lambda k: bool(res[k]['cfg'].get('styles')) if k in res else False).astype(bool)
tab = pd.concat([tab[~dsm], pd.DataFrame([V4], index=['v4 (reference log)'])])
display(tab.sort_values('lu').style.format('{:.4f}', subset=list(V4)))
if dsm.any():      # fine-tuned arms: held-out = DSM games only, so compared among themselves (cnn_d ~ v4df)
    ft = pd.DataFrame({k: dict(r['final'], epochs=len(r['hist'])) for k, r in res.items() if r['cfg'].get('styles')}).T
    display(ft.sort_values('lu').style.format('{:.4f}', subset=list(V4)).set_caption('single-team fine-tunes (own-team hold-out)'))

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
Each arm plays every opponent in `kagg_s67/opponents/` on fresh seeds in both seats, using CPU worker processes (torch, 1 thread each). Decoding matches `src/agent.py`: legal-op mask, calibrated market thresholds, same-turn SELL clamp, and the last-day dump. Rows append to `runs2/gauntlet.jsonl`, and finished games are skipped on re-run.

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
arms = [(lab, a, st) for lab, a, st in GAUNTLET_ARMS if os.path.exists(f'{RUNS}/{a}.pt')]
print('arms', [a[0] for a in arms], 'missing', [a[0] for a in GAUNTLET_ARMS if a not in arms])
seeds = [SEED_BASE + 104729 * i for i in range(GAUNTLET_SEEDS)]
# opponent-major within each seed block: every arm has v4df results first, so a partial run is already comparable
jobs = [(lab, f'{RUNS}/{a}.pt', o, p, s, seat, st) for o, p in sorted(OPPONENTS.items(), key=lambda kv: kv[0] != 'v4df')
        for lab, a, st in arms for s in seeds for seat in (0, 1) if (lab, o, s, seat) not in done]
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
                    own=d['me'].mean(), opp_own=d['them'].mean(), agent_errors=d['errors'].sum(),
                    opp_errors=d['opp_errors'].sum(), ms_max=d['ms_max'].max()))
summary = pd.DataFrame(out).sort_values(['opp', 'margin'], ascending=[True, False])
display(summary.style.format({'win_pct': '{:.0f}', 'margin': '{:+,.0f}', 'se_world': '{:,.0f}', 'own': '{:,.0f}',
                              'opp_own': '{:,.0f}', 'ms_max': '{:.0f}'}))
# sanity: opponents must finish near $100k; ~$20 means they starved (timeouts), and the run is invalid
summary.to_csv(RUNS + '/gauntlet_summary.csv', index=False)

# paired vs the CNN control (cnn_d = the v4df recipe, else cnn): same opponent, seed and seat
BASE = BASE_ARM if BASE_ARM in set(g['arm']) else None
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
- Opponents must finish near $100k (`opp_own`). About $20 means they starved on timeouts, and the run is invalid.
- An arm **clears** if it beats `vit` paired vs `v4df` and vs the `vit` build by more than the per-world ±, without losing to v2f/v4f. Held-out lu alone doesn't decide: `vit_d` had the best lu and the worst games.
- Bring `runs2/<winner>.pt` home. `experiments/sub67_seqbc/build_vit.py NAME PT STYLE` builds the Kaggle main.py (STYLE 0 for DSM-style labels, 2 for `@mmpq` / `vit2_m`).
''')

nb = dict(cells=cells, metadata=dict(accelerator='GPU', colab=dict(provenance=[], gpuType='RTX_PRO_6000'),
                                     kernelspec=dict(display_name='Python 3', name='python3'),
                                     language_info=dict(name='python')),
          nbformat=4, nbformat_minor=0)
path = os.path.join(HERE, 's67_seqbc_colab.ipynb')
json.dump(nb, open(path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote', path, len(cells), 'cells')
