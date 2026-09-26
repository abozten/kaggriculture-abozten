"""Summarize DSM-tape-vs-X games: python show.py RUN.jsonl [EPS.json]"""
import json, sys
sel = {e[0]: e for e in json.load(open(sys.argv[2] if len(sys.argv) > 2 else 'submissions/submission_59/runs/e0_eps.json'))}
tot = []; 
for l in open(sys.argv[1]):
    r = json.loads(l)
    if 'error' in r: print(r['error'][-300:]); continue
    ds = 0 if not r['a'].startswith('x') else 1
    name = r['a'] if ds == 0 else r['b']
    ep = int(name.split('_')[-1]) if name.split('_')[-1].isdigit() else None
    e = sel.get(ep)
    tot.append(r['m'][ds] - r['m'][1 - ds])
    print(name, 'orig %.0fk' % (e[4] / 1e3) if e else '', '| ours %.0fk vs %.0fk  margin %+.1fk' % (r['m'][ds] / 1e3, r['m'][1 - ds] / 1e3, (r['m'][ds] - r['m'][1 - ds]) / 1e3))
print('mean margin %+.1fk  wins %d/%d' % (sum(tot) / len(tot) / 1e3, sum(t > 0 for t in tot), len(tot)))
