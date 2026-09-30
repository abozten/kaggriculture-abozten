"""Completeness-aware paired reporting. Never converts incomplete results to a promotion."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import numpy as np


def interval(values):
    if not values:return None
    v=np.asarray(values,float)
    means=np.random.default_rng(20260930).choice(v,(4000,len(v)),replace=True).mean(1)
    return dict(n=len(v),mean=float(v.mean()),median=float(np.median(v)),
                ci95=list(map(float,np.quantile(means,[.025,.975]))))


def main(run):
    run=Path(run);report=dict(status='experimental_not_promoted',pinned={},live={})
    report['limitations']=[
        'The 121 MMPQ worlds were previously examined; they are an external fidelity audit, not a new unseen test.',
        'Pinned rivals use recorded actions and can starve after the clone changes the market; pinned gains are diagnostic.',
        'Market labels lose quantities and order; this experiment preserves that representation.',
        'Batched Torch gameplay can diverge from exported NumPy; official NumPy check is a separate stage.',
        'Live opponents are our lineage. A wider fresh field and disjoint holdout are required for promotion.',
        'Victor has no external teacher-world audit in this bundle.'
    ]
    for mode in ('pinned','live'):
        path=run/(mode+'.jsonl')
        if not path.exists():continue
        allrows=[json.loads(x) for x in path.read_text().splitlines()]
        rows=[r for r in allrows if 'error' not in r and 'm' in r]
        expected=json.loads(path.with_suffix('.manifest.json').read_text())['jobs']
        expected_keys={(a,('tape' if mode=='pinned' else b),s) for a,b,s in expected}
        unique={(r['a'],r['b'],r['seed']):r for r in rows}
        report[mode]['coverage']=dict(expected=len(expected_keys),successful=len(expected_keys&unique.keys()),
                                      errors=sum('error' in r for r in allrows),
                                      complete=expected_keys<=unique.keys())
        if mode=='pinned':
            by=defaultdict(dict)
            for r in unique.values():by[r['a']][r['seed']]=r
            base=by.get('s67_whyb_R4',{})
            for name,data in by.items():
                vals=list(data.values());paired=sorted(data.keys()&base.keys())
                report[mode][name]=dict(n=len(vals),win_rate=sum(r['margin']>0 for r in vals)/len(vals),
                    margin=interval([r['margin'] for r in vals]),
                    delta_R4=interval([data[e]['margin']-base[e]['margin'] for e in paired]),
                    own_cash_gap_from_teacher=interval([r['m'][r['us']]-(r['teacher_money'][r['us']] if 'teacher_money' in r else
                        __import__('clone_bench').world(str(r['seed'])+'.json')['teacher_money'][r['us']]) for r in vals]),
                    rival_cash_gap_from_record=interval([r['m'][1-r['us']]-__import__('clone_bench').world(str(r['seed'])+'.json')['teacher_money'][1-r['us']] for r in vals]),
                    low_rival_cash=sum(r['m'][1-r['us']]<40000 for r in vals),
                    low_own_cash=sum(r['m'][r['us']]<40000 for r in vals),shops_ok=all(r['shops_ok'] for r in vals))
        else:
            by=defaultdict(dict)
            names={r['a'] for r in unique.values()}|{r['b'] for r in unique.values()}
            candidates={n for n in names if n.startswith('s67_c2h_') or n in ('s67_mmL','s67_vicT','s67_whyb_R4')}
            for c in candidates:
                for r in unique.values():
                    for seat in (0,1):
                        if (r['a'],r['b'])[seat]==c:
                            opp=(r['a'],r['b'])[1-seat]
                            by[c][opp,r['seed'],seat]=r['m'][seat]-r['m'][1-seat]
            for c,data in by.items():
                entry={}
                for o in ('s67_whyb_R4','s67_dsmT_R4a'):
                    keys={k for k in data if k[0]==o}
                    paired=keys&by['s67_whyb_R4'].keys()
                    # Collapse both seats within each seed before bootstrapping uncertainty.
                    deltas=defaultdict(dict)
                    for k in paired:deltas[k[1]][k[2]]=data[k]-by['s67_whyb_R4'][k]
                    pairs=[sum(v.values())/2 for v in deltas.values() if set(v)=={0,1}]
                    entry[o]=dict(games=len(keys),wins=sum(data[k]>0 for k in keys),
                        seed_clustered_delta_R4=interval(pairs),complete_seed_pairs=len(pairs))
                report[mode][c]=entry
    official=run/'official_numpy.jsonl'
    if official.exists():
        vals=[json.loads(x) for x in official.read_text().splitlines()]
        report['official_numpy']=dict(games=len(vals),valid=sum(r.get('valid',False) for r in vals),
                                      rows=vals)
    (run/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return report


if __name__=='__main__':main(sys.argv[1])
