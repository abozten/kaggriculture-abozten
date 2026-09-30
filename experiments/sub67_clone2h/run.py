"""Linux Colab orchestration with bounded subprocess groups and persisted stage status."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def official(run):
    sys.path.insert(0,str(ROOT/'experiments/sub67_entitybc'))
    import evaluate as EV
    selection=json.loads((run/'mmL_selection.json').read_text())['winner']
    candidates={selection['arm']:selection['package'],
                'whyb_R4':str(HERE/'inputs/baselines/whyb_R4/main.py')}
    opponents={'dsmT_R4a':str(HERE/'inputs/baselines/dsmT_R4a/main.py')}
    EV.run(run/'official_numpy.jsonl',candidates,opponents,
           EV.seed_list('clone2h-official-20260930',1),workers=4)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--minutes',type=float,default=120)
    ap.add_argument('--epochs',type=int,default=18)
    ap.add_argument('--batch',type=int,default=512)
    ap.add_argument('--seeds',type=int,default=24)
    ap.add_argument('--procs',type=int,default=6)
    ap.add_argument('--threads',type=int,default=8)
    ap.add_argument('--official-only',action='store_true')
    a=ap.parse_args();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
    if a.official_only:return official(a.out)
    assert os.name=='posix', 'Time-limited process-group runner is for Linux/Colab. Use train.py for local smoke.'
    assert importlib.metadata.version('kaggle-environments')=='1.32.7'
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
    os.environ['S67_SRC']=str(ROOT/'experiments/sub67_entitybc/src')
    os.environ['S67_NSTYLE']='32'
    os.environ['S67_OPP_DETAIL']='0'
    sys.path.insert(0,str(ROOT/'experiments/sub67_entitybc'))
    import entity_bc as E
    config={k:v for k,v in vars(a).items() if k not in ('minutes','out','official_only')}
    config['input_sha256']=E.digest(HERE/'inputs/bundle_manifest.json')
    E.guard_manifest(a.out/'runner.manifest.json',config)
    started=time.monotonic();end=started+a.minutes*60
    status={};log=open(a.out/'runner.log','a',buffering=1)

    def say(s):print(s,flush=True);log.write(s+'\n')

    def stage(name,cmd,minutes):
        # Preserve time for the report and Drive export even if jobs never finish.
        seconds=min(minutes*60,end-time.monotonic()-180)
        if seconds<=0:
            status[name]=dict(state='skipped_time_budget');return
        stage_log=a.out/(name+'_stdout.log')
        say(f'{name}: cap {seconds/60:.1f} min; log {stage_log}')
        t0=time.monotonic()
        with stage_log.open('a',buffering=1) as out:
            proc=subprocess.Popen(cmd,cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
            while proc.poll() is None and time.monotonic()-t0<seconds:
                try:proc.wait(timeout=min(30,max(0.1,seconds-(time.monotonic()-t0))))
                except subprocess.TimeoutExpired:pass
                if proc.poll() is None:
                    progress=a.out/(name+'.log')
                    recent=(progress if progress.exists() else stage_log).read_text(errors='replace').splitlines()[-1:]
                    if recent:say(f'{name}: {recent[0]}')
            timed_out=proc.poll() is None
            if timed_out:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
        status[name]=dict(state='time_cap_incomplete' if timed_out else ('complete' if proc.returncode==0 else 'failed'),
                          exit_code=proc.returncode,seconds=time.monotonic()-t0)
        E.atomic_json(a.out/'stage_status.json',status)
        say(name+': '+json.dumps(status[name]))
    python=sys.executable
    train_minutes=min(60,a.minutes*.5)
    stage('training',[python,'-u',str(HERE/'train.py'),'--out',str(a.out),'--epochs',str(a.epochs),
          '--batch',str(a.batch),'--minutes',str(max(0.1,train_minutes-3))],train_minutes)
    if (a.out/'mmL_selection.json').exists():
        for name,cap in [('pinned',20),('live',25)]:
            stage(name,[python,'-u',str(HERE/'clone_bench.py'),name,str(a.out),
                  '--procs',str(a.procs),'--threads',str(a.threads),'--seeds',str(a.seeds)],cap)
        stage('official',[python,'-u',str(HERE/'run.py'),'--out',str(a.out),'--official-only'],5)
    sys.path[:0]=[str(HERE),str(ROOT/'submissions/submission_67/tools')]
    import report
    report.main(a.out)
    E.atomic_json(a.out/'stage_status.json',status)
    say(f'Total {((time.monotonic()-started)/60):.1f} min. Experimental; see report.json coverage.')
    log.close()
    if status.get('training',{}).get('state')=='failed':sys.exit(1)


if __name__=='__main__':main()
