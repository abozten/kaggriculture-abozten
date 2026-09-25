#!/usr/bin/env python3
"""Group-level anatomy of the field scan vs sub 53's ladder seats.

    python tools/fieldreport.py LB.csv runs/field2.jsonl [../submission_53/runs/anat_sub53lad.jsonl]

Groups: seats by leaderboard band of their team (3000+, 2900s, 2800s, 2700s, 2500-2700), public-agent
clones (exact prefix >= 700 steps, labelled by lineage), and sub 53's own ladder seats.
Per group: final money, sale cash and units by item, premium sale price, land days, peak animals,
hires, plantings. Money-weighted averages over seats.
"""
import csv, collections, json, statistics as S, sys

ITEMS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER')


def tot(v):
    return sum(v) if isinstance(v, list) else v


def seat_stats(a):
    c = a.get('cash', {})
    g = lambda k: c.get(k, [0, 0])
    units = lambda k: tot(g(k)[0]); cash = lambda k: tot(g(k)[1])
    r = dict(money=a['money'], margin=a['money'] - a['opp_money'])
    for it in ITEMS:
        r['sell$_' + it] = cash('SELL:' + it); r['sellu_' + it] = units('SELL:' + it)
    r['buy$_WHEAT'] = -cash('BUY_PRODUCT:WHEAT'); r['buyu_WHEAT'] = units('BUY_PRODUCT:WHEAT')
    r['buy$_FERT'] = -cash('BUY_PRODUCT:FERTILIZER')
    r['seeds$'] = -sum(cash(k) for k in c if k.startswith('BUY_SEED'))
    r['animals$'] = -sum(cash(k) for k in c if k.startswith('BUY_ANIMAL'))
    r['hire$'] = -cash('HIRE:?') if 'HIRE:?' in c else -sum(cash(k) for k in c if k.startswith('HIRE'))
    q = a.get('quad_day', {})
    for k in ('NE', 'SW', 'SE'):
        r['land_' + k] = q.get(k, 30)
    for sp in ('GOOSE', 'COW', 'SHEEP'):
        r['n_' + sp] = a.get('animals', {}).get(sp, {}).get('max_count', 0)
    r['hires'] = sum(a.get('hires_by_day', []))
    for crop in ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON'):
        r['plant_' + crop] = tot(a.get('planted', {}).get(crop, 0))
    return r


def main():
    lb = {r['TeamName']: float(r['Score']) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig'))}
    groups = collections.defaultdict(list)
    for line in open(sys.argv[2], encoding='utf-8'):
        g = json.loads(line)
        if 'error' in g or not g.get('anat') or 'error' in g['anat'][0]:
            continue
        for s in (0, 1):
            a = g['anat'][s]; a['money'] = g['money'][s]; a['opp_money'] = g['money'][1 - s]
            st = seat_stats(a)
            idn = g['seats'][s]
            sc = lb.get(g['names'][s])
            if idn['n'] >= 700:
                groups['clone:' + idn['best']].append(st)
            if sc is None:
                continue
            b = '3000+' if sc >= 3000 else '2900s' if sc >= 2900 else '2800s' if sc >= 2800 else '2700s' if sc >= 2700 else '2500-2700'
            groups[b].append(st)
    if len(sys.argv) > 3:
        for line in open(sys.argv[3], encoding='utf-8'):
            a = json.loads(line)
            if a.get('label') == 'abozten' and a.get('opp') != 'abozten':
                groups['sub53'].append(seat_stats(a))
    order = ['3000+', '2900s', '2800s', '2700s', '2500-2700', 'sub53'] + sorted(k for k in groups if k.startswith('clone:'))
    order = [k for k in order if groups.get(k)]
    keys = list(groups[order[0]][0].keys())
    print('%-22s' % 'metric' + ''.join('%12s' % k[:12] for k in order))
    print('%-22s' % 'n seats' + ''.join('%12d' % len(groups[k]) for k in order))
    for key in keys:
        vals = []
        for k in order:
            v = [x[key] for x in groups[k]]
            vals.append(S.mean(v))
        fmt = '%12.0f' if max(abs(x) for x in vals) >= 100 else '%12.1f'
        print('%-22s' % key + ''.join(fmt % x for x in vals))
    print('%-22s' % 'win rate' + ''.join('%12.2f' % (sum(x['margin'] > 0 for x in groups[k]) / len(groups[k])) for k in order))
    # premium unit prices
    for it in ('STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'TOMATO', 'CARROT', 'WHEAT', 'FERTILIZER'):
        row = []
        for k in order:
            u = sum(x['sellu_' + it] for x in groups[k]); c = sum(x['sell$_' + it] for x in groups[k])
            row.append(c / u if u else 0)
        print('%-22s' % ('price_' + it) + ''.join('%12.1f' % x for x in row))


if __name__ == '__main__':
    main()
