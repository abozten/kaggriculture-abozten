"""Independent review of returned Colab rows; compare selected clone with original mmL."""
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
RUN=HERE/'review_results'
CAND='s67_c2h_mmL_market'
OLD='s67_mmL'
R4='s67_whyb_R4'


def interval(values):
    v=np.asarray(values,dtype=float)
    if not len(v):return None
    means=np.random.default_rng(20260930).choice(v,(10000,len(v)),replace=True).mean(1)
    return dict(n=len(v),mean=float(v.mean()),median=float(np.median(v)),
                ci95=list(map(float,np.quantile(means,[.025,.975]))))


def main():
    worlds=json.loads((HERE/'inputs/worlds.json').read_text(encoding='utf-8'))
    pinned=[json.loads(x) for x in (RUN/'pinned.jsonl').read_text().splitlines()]
    live=[json.loads(x) for x in (RUN/'live.jsonl').read_text().splitlines()]
    report=dict(status='rejected_for_promotion',selected_arm='mmL_market',pinned={},live={},training={})
    report['runtime']=json.loads((RUN/'stage_status.json').read_text())
    report['complete_and_error_free']=True
    for name,rows in [('pinned',pinned),('live',live)]:
        manifest=json.loads((RUN/(name+'.manifest.json')).read_text())
        expected={(a,'tape' if name=='pinned' else b,s) for a,b,s in manifest['jobs']}
        successful={(r['a'],r['b'],r['seed']) for r in rows if 'm' in r and 'error' not in r}
        assert len(rows)==len(successful)==len(expected) and successful==expected
        assert not any('error' in r for r in rows)
    pm={name:{r['seed']:r for r in pinned if r['a']==name} for name in (CAND,OLD,R4)}
    eps=sorted(pm[CAND])
    assert set(map(str,eps))==set(worlds) and all(set(pm[n])==set(eps) for n in pm)
    for name,data in pm.items():
        report['pinned'][name]=dict(games=len(data),wins=sum(r['margin']>0 for r in data.values()),
            paired_delta_original_mmL=interval([data[e]['margin']-pm[OLD][e]['margin'] for e in eps]),
            teacher_own_cash_MAE=float(np.mean([abs(data[e]['m'][data[e]['us']]-worlds[str(e)]['teacher_money'][data[e]['us']]) for e in eps])),
            teacher_margin_MAE=float(np.mean([abs(data[e]['margin']-data[e]['rec_margin']) for e in eps])),
            paired_own_cash_delta_original_mmL=interval([data[e]['m'][data[e]['us']]-pm[OLD][e]['m'][pm[OLD][e]['us']] for e in eps]),
            flips_vs_original_mmL=dict(gain=sum(data[e]['margin']>0>=pm[OLD][e]['margin'] for e in eps),
                                       loss=sum(pm[OLD][e]['margin']>0>=data[e]['margin'] for e in eps)))
    margins={}
    for name in (CAND,OLD,R4):
        cells={}
        for r in live:
            for seat in (0,1):
                if (r['a'],r['b'])[seat]==name:
                    cells[((r['a'],r['b'])[1-seat],r['seed'],seat)]=r['m'][seat]-r['m'][1-seat]
        margins[name]=cells
    for opp in (R4,'s67_dsmT_R4a'):
        keys=sorted(k for k in margins[CAND] if k[0]==opp)
        assert len(keys)==48 and all(k in margins[OLD] and k in margins[R4] for k in keys)
        seeds=sorted({k[1] for k in keys})
        assert len(seeds)==24
        for name in (CAND,OLD,R4):
            x=[margins[name][k] for k in keys]
            report['live'].setdefault(name,{})[opp]=dict(games=len(x),wins=sum(v>0 for v in x),ties=sum(v==0 for v in x),
                mean_margin=float(np.mean(x)),
                paired_delta_original_mmL_seed_clustered=interval([
                    np.mean([margins[name][opp,s,seat]-margins[OLD][opp,s,seat] for seat in (0,1)]) for s in seeds]))
    seeds=sorted({k[1] for k in margins[CAND] if k[0]==R4})
    report['live']['pooled_delta_original_mmL_seed_clustered']=interval([
        np.mean([margins[CAND][opp,s,seat]-margins[OLD][opp,s,seat]
                 for opp in (R4,'s67_dsmT_R4a') for seat in (0,1)]) for s in seeds])
    selected=json.loads((RUN/'mmL_selection.json').read_text())
    parent=json.loads((HERE/'inputs/parent_manifest.json').read_text())
    parent_eps={m['ep'] for m in parent['games']}
    for arm in selected['arms']:
        name=arm['arm'];pkg=RUN/'packages'/name/'main.py'
        assert hashlib.sha256(pkg.read_bytes()).hexdigest()==arm['sha256']
        manifest=json.loads((RUN/name/'manifest.json').read_text())
        splits=manifest['splits']
        assert not {int(ep) for ep,s in splits.items() if s!='train'} & parent_eps
        assert not set(splits)&set(worlds)
        history=json.loads((RUN/name/'metrics.json').read_text())['history']
        best=next(r for r in history if r['epoch']==arm['epoch'])
        assert best['selection_score']==arm['score']
        phases={p:dict(unit_accuracy=v['correct']/v['units'],joint_encoded_turn_accuracy=v['joint']/v['turns'],
                       market_encoded_turn_accuracy=v['market']/v['turns']) for p,v in best['phase_counts'].items()}
        report['training'][name]=dict(best_epoch_zero_based=arm['epoch'],trained_epochs=len(history)-1,
            metrics={k:best[k] for k in ('selection_score','unit_accuracy','whole_unit_turn_accuracy',
                                        'joint_turn_accuracy','nonzero_bucket_accuracy')},
            phases=phases,market_key_counts=best['market_key_counts'])
    official=[json.loads(x) for x in (RUN/'official_numpy.jsonl').read_text().splitlines()]
    assert len(official)==4 and all(r['valid'] for r in official)
    report['official_numpy']=dict(valid_games=4,candidate_games=2,independent_seeds=1,
                                  candidate_max_ms=max(r['ms_max'] for r in official if r['arm']=='mmL_market'))
    report['limitations']=[
        'Original mmL and the new model use different fine-tune splits; this does not isolate the market-loss change.',
        'Only the internally selected market arm received full-game evaluation. Long and turn remain unverified in gameplay.',
        'Pinned tests replay recorded opponents. Teacher cash proximity does not establish action fidelity.',
        'Joint-turn accuracy is on encoded labels with unmasked unit argmax, not exact engine actions.',
        'The four NumPy games test execution on one seed; they do not reproduce the full GPU screen.',
        'The 121 MMPQ worlds were previously examined. A new future teacher cohort is needed for new selection.'
    ]
    (RUN/'independent_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('status','pinned','live','official_numpy')},indent=2))
    print('Market phase fidelity:',report['training']['mmL_market']['phases'])


if __name__=='__main__':main()
