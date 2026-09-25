"""Turn-level race trace of one item in one seed: top game vs sub 54 game.
    python tools/racetrace.py SEED ITEM [DAY_FROM DAY_TO]"""
import json, sys, collections
seed, item = int(sys.argv[1]), sys.argv[2]
d0, d1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 30)
meta = {m['seed']: m for m in json.load(open('runs/sameworld_meta.json'))}[seed]
ts = meta['topseat']
for tag, f in (('TOP ' + meta['top'], 'runs/race_top.jsonl'), ('SUB54', 'runs/race_sub54.jsonl')):
    g = next(json.loads(l) for l in open(f, encoding='utf-8') if json.loads(l)['seed'] == seed)
    per = collections.defaultdict(lambda: [[0, 0.0, None], [0, 0.0, None]])
    for step, pid, op, it, price, inv in g['units']:
        if it != item or op != 'SELL': continue
        x = per[step][0 if pid == ts else 1]; x[0] += 1; x[1] += price; x[2] = x[2] or inv
    tot = [[0, 0.0], [0, 0.0]]
    print('==', tag, ' (me = the top/sub54 seat, cl = clone)  money', g['money'])
    line = []
    for step in sorted(per):
        for k in (0, 1):
            tot[k][0] += per[step][k][0]; tot[k][1] += per[step][k][1]
        if d0 <= step // 24 < d1:
            me, cl = per[step]
            line.append('d%02dh%02d inv%s me %s cl %s' % (step // 24, step % 24, g['inv'][step][item],
                        '%2dx%5.0f' % (me[0], me[1] / me[0]) if me[0] else '  -     ', '%2dx%5.0f' % (cl[0], cl[1] / cl[0]) if cl[0] else '  -'))
    print('\n'.join(line))
    print('   totals: me %d units $%.0f avg %.1f | clone %d units $%.0f avg %.1f' % (tot[0][0], tot[0][1], tot[0][1] / max(1, tot[0][0]), tot[1][0], tot[1][1], tot[1][1] / max(1, tot[1][0])))
