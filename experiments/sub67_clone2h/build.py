"""Freeze the small, credential-free Colab input bundle and generate its notebook."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INPUTS=HERE/'inputs'
INPUTS.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT))
import replaylib as RL
sys.path.insert(0,str(ROOT/'experiments/sub67_entitybc/src'))
import feat as F


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def aggregate(orders):
    result=Counter()
    for o in (orders or [])[:10]:
        if not o:continue
        k=tuple(o[:1] if o[0] in ('HIRE','BUY_LAND') else o[:2])
        result[k]+=1 if len(k)==1 else int(o[2])
    return dict(result)


def prepare_worlds():
    eps=sorted({int(e) for e in (ROOT/'scratch/goal2800/mm_ood_clean.txt').read_text().split()})
    assert len(eps)==121
    worlds={};audit=dict(turns=0,nonempty_turns=0,exact_order_turns=0,aggregate_exact_turns=0)
    episode_sources={}
    for i,ep in enumerate(eps):
        path=ROOT/f'scratch/goal2800/mm_ood/episode-{ep}-replay.json'
        cache=Path(RL.cache_path(path))
        # Read existing cache only; do not write outside the project workspace.
        data=RL._loads(cache.read_bytes()) if RL._fresh(str(path),str(cache)) else RL.load(str(path),full=True)
        st=data['steps'];names=data['info']['TeamNames'];us=names.index('M & M & P & Q');rival=1-us
        spawns={}
        for t in range(24,len(st),24):
            a=st[t-1][0]['observation']['farms'][rival]['tiles']
            b=st[t][0]['observation']['farms'][rival]['tiles']
            spawns[t//24-1]=[(x,y) for y in range(len(b)) for x in range(len(b)) if a[y][x] is None
                            and isinstance(b[y][x],dict) and b[y][x].get('kind')=='WEED']
        worlds[str(ep)]=dict(seed=data['info']['seed'],us=us,shops=st[-1][0]['observation']['town']['unlocked_shops'],
            actions=[s[rival].get('action') for s in st],spawns=spawns,
            rec=data['rewards'][us]-data['rewards'][rival],rival=names[rival],
            teacher_money=data['rewards'],teacher_subs=data['info'].get('SubmissionIds'))
        for s in st[1:]:
            orders=(s[us].get('action') or {}).get('market') or []
            decoded=F.market_orders(F.market_labels(orders))
            audit['turns']+=1;audit['nonempty_turns']+=bool(orders)
            audit['exact_order_turns']+=orders[:10]==decoded
            audit['aggregate_exact_turns']+=aggregate(orders)==aggregate(decoded)
        episode_sources[str(ep)]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path))
        if (i+1)%20==0:print('Frozen teacher worlds',i+1,'/',len(eps),flush=True)
    (INPUTS/'worlds.json').write_text(json.dumps(worlds,separators=(',',':')),encoding='utf-8')
    (INPUTS/'representation_audit.json').write_text(json.dumps(audit,indent=2))
    (INPUTS/'world_sources.json').write_text(json.dumps(episode_sources,indent=2))
    print('Lossy-label audit',audit,flush=True)


def notebook(bundle_sha):
    cells=[]
    def md(s):cells.append(dict(cell_type='markdown',metadata={},source=s.strip().splitlines(True)))
    def code(s):cells.append(dict(cell_type='code',metadata={},execution_count=None,outputs=[],source=s.strip().splitlines(True)))
    md('''# Two-hour Sub 67 clone fidelity experiment

Put `sub67_clone2h_bundle.zip` in **MyDrive/kagg_s67/**, select your GPU runtime, then **Run all**.
The bundle includes 185 MMPQ and 333 Victor games, the exact parent checkpoint, frozen references,
and 121 compact MMPQ teacher-seat worlds. No Kaggle credentials or downloads are needed.

MMPQ is the teacher. Three MMPQ ablations: **long** (no smoothing, longer cosine training), **market** (only positive-market
loss increased 4×), **turn** (only equal unit-loss weighting per turn). All start from the same parent.
Calibration and selection use disjoint internal episode splits. The 121 external worlds are used only
after selection. They were previously examined and are not a new unseen test. Victor's data is included
for optional separate work; the default run trains MMPQ only. R4 and dsmT_R4a are comparison opponents.

Default budget: 60 minutes training, 20 pinned audit, 25 live games, 5 official NumPy checks, with 10 minutes
reserved for startup/export. These are caps, not predicted durations. The runtime reports measured progress;
timed-out stages remain incomplete and resumable. Existing results use manifests and immutable hashes.
All outputs remain **experimental, not promoted**. If you edit options or code, change `RUN_TAG`.

This preserves the existing lossy market action vocabulary. `representation_audit.json` reports how much
teacher action information is lost even before training. Pinned money and live wins cannot replace fidelity.
''')
    code('''from google.colab import drive
drive.mount('/content/drive')
from pathlib import Path
DRIVE = Path('/content/drive/MyDrive/kagg_s67')
RUN_TAG = 'clone2h_20260930_v1'  # change for changed inputs/options
RUN = DRIVE / RUN_TAG
BUNDLE = DRIVE / 'sub67_clone2h_bundle.zip'
MINUTES = 120
EPOCHS = 18
BATCH = 512
SEEDS = 24
PROCESSES = 6
GAME_THREADS = 8
''')
    code('''import subprocess, sys, time
WALL_START = time.monotonic()
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'kaggle-environments==1.32.7',
                'threadpoolctl'], check=True)
# Keep the runtime's CUDA-compatible Torch installation.
import torch, os, platform
assert torch.cuda.is_available(), 'Select a GPU runtime first.'
print('GPU:', torch.cuda.get_device_name(0), 'VRAM GB:', round(torch.cuda.get_device_properties(0).total_memory/2**30,1))
print('CPU threads:', os.cpu_count(), 'Torch:', torch.__version__, 'Python:', platform.python_version())
assert torch.cuda.is_bf16_supported(), 'This recipe requires BF16-capable GPU training.'
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
''')
    code(f'''import hashlib, json, zipfile, shutil
EXPECTED_SHA = {bundle_sha!r}
assert BUNDLE.is_file(), 'Put the bundle in MyDrive/kagg_s67/.'
LOCAL_ZIP = Path('/content/sub67_clone2h_bundle.zip')
shutil.copy2(BUNDLE, LOCAL_ZIP)
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(8*1024*1024), b''): h.update(b)
    return h.hexdigest()
assert digest(LOCAL_ZIP)==EXPECTED_SHA, 'Input bundle differs from this notebook.'
ROOT = Path('/content/clone2h_repo')
ROOT.mkdir(exist_ok=True)
with zipfile.ZipFile(LOCAL_ZIP) as z:
    for member in z.infolist():
        target=(ROOT/member.filename).resolve()
        assert target.is_relative_to(ROOT.resolve()), 'Invalid archive path'
    z.extractall(ROOT)
HERE = ROOT/'experiments/sub67_clone2h'
manifest=json.loads((HERE/'inputs/bundle_manifest.json').read_text())
for name, expected in manifest['files'].items():
    assert digest(ROOT/name)==expected, name
print('All',len(manifest['files']),'input hashes verified')
print(json.loads((HERE/'inputs/representation_audit.json').read_text()))
RUN.mkdir(parents=True,exist_ok=True)
''')
    code('''# One orchestration process owns time caps, checkpoint resume, and final reporting.
remaining=max(1, MINUTES-(time.monotonic()-WALL_START)/60)
cmd=[sys.executable, '-u', str(HERE/'run.py'), '--out', str(RUN), '--minutes', str(remaining),
     '--epochs', str(EPOCHS), '--batch', str(BATCH), '--seeds', str(SEEDS),
     '--procs', str(PROCESSES), '--threads', str(GAME_THREADS)]
result=subprocess.run(cmd,cwd=ROOT)
print('Runner exit:',result.returncode)
''')
    code('''import zipfile
report=RUN/'report.json'
if report.exists():
    print(report.read_text())
else:
    print('No completed report; inspect runner.log and resume this same notebook.')
result_zip=DRIVE/(RUN_TAG+'_results.zip')
with zipfile.ZipFile(result_zip,'w',zipfile.ZIP_DEFLATED) as z:
    for p in RUN.rglob('*'):
        if p.is_file() and p.suffix!='.tmp': z.write(p,p.relative_to(RUN))
print('Saved',result_zip)
from google.colab import files
files.download(str(result_zip))
''')
    md('''## Read the result
`mmL_selection.json` chooses the checkpoint using internal imitation metrics only. `report.json` reports
coverage, paired margins, teacher cash gaps, rival cash changes, and seed-clustered live confidence intervals.
Compare the selected MMPQ clone with the original mmL and R4 on the same worlds. A high pin win rate accompanied
by a large rival cash drop is not evidence of faithful cloning. The official NumPy stage checks runtime and
full-game execution on a tiny live subset; it cannot establish competitive improvement.

`packages/<arm>/main.py` is self-contained NumPy with full-precision weights and strict exception reporting.
It is an experimental artifact. Do not upload it based only on this notebook. Interrupted stages retain
complete JSONL rows and the last completed training epoch; rerun with the same tag to resume. The time cap
applies to each resumed invocation, not the combined time of every session.
''')
    value=dict(cells=cells,metadata=dict(kernelspec=dict(display_name='Python 3',language='python',name='python3'),
                  colab=dict(name='sub67_clone2h_colab.ipynb'),accelerator='GPU'),nbformat=4,nbformat_minor=5)
    (HERE/'sub67_clone2h_colab.ipynb').write_text(json.dumps(value,indent=1),encoding='utf-8')


def main():
    prepare_worlds()
    parent=ROOT/'experiments/sub67_entitybc/worker_tokens/1bd911a1879498de/worker_hybrid.pt'
    shutil.copy2(parent,INPUTS/'worker_hybrid.pt')
    shutil.copy2(parent.with_suffix('.manifest.json'),INPUTS/'parent_manifest.json')
    for name in ('mmL','vicT','whyb_R4','dsmT_R4a'):
        dst=INPUTS/'baselines'/name/'main.py';dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/'submissions/submission_67/build'/name/'main.py',dst)
    files=[ROOT/'fastsim.py']
    files += [HERE/p for p in ('train.py','run.py','clone_bench.py','report.py','README.md')]
    files += [ROOT/'experiments/sub67_entitybc'/p for p in ('entity_bc.py','base_bc.py','np_policy.py','evaluate.py')]
    files += list((ROOT/'experiments/sub67_entitybc/src').glob('*.py'))
    files += [ROOT/'experiments/sub67_seqbc/s67tx.py']
    files += [ROOT/'submissions/submission_67/tools'/p for p in ('bgauntlet.py','bpin.py','train.py')]
    files += list((ROOT/'submissions/submission_67/src').glob('*.py'))
    files += [ROOT/'submissions/submission_53/tools'/p for p in ('gauntlet.py','gauntlet_fast.py')]
    for team in ('mmL','vicT'):
        d=ROOT/('submissions/submission_67/data6_'+team)
        files += [d/'index.jsonl']
        rows=[json.loads(x) for x in (d/'index.jsonl').read_text(encoding='utf-8').splitlines()]
        assert all(r['ok'] for r in rows)
        assert len(rows)==(185 if team=='mmL' else 333)
        assert not {str(r['ep']) for r in rows}&set(json.loads((INPUTS/'worlds.json').read_text()))
        files += [d/f"{r['ep']}_{r['seat']}.npz" for r in rows]
    files += [p for p in INPUTS.rglob('*') if p.is_file() and p.name!='bundle_manifest.json']
    files=sorted(set(files))
    manifest=dict(files={p.relative_to(ROOT).as_posix():sha(p) for p in files},
                  teacher_worlds=121,training_seat_games=dict(mmL=185,vicT=333),engine='1.32.7',
                  status='experimental_not_promoted')
    (INPUTS/'bundle_manifest.json').write_text(json.dumps(manifest,indent=2))
    files.append(INPUTS/'bundle_manifest.json')
    bundle=HERE/'sub67_clone2h_bundle.zip'
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for p in files:z.write(p,p.relative_to(ROOT).as_posix())
    notebook(sha(bundle))
    print('Built',len(files),'files;',round(bundle.stat().st_size/2**20,1),'MiB;',sha(bundle),flush=True)


if __name__=='__main__':main()
