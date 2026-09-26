"""How early does a non-clone rival reveal itself? Tile-signature distance between the two farms."""
import glob, json, os, sys
REP = 'submissions/submission_58/runs/official_replays'
def sig(t):
    if t is None or t == 'LOCKED': return t
    return (t.get('kind'), t.get('crop') or t.get('animal'))
def dist(o, s):
    fa, fb = o['farms'][s]['tiles'], o['farms'][1 - s]['tiles']
    return sum(sig(fa[y][x]) != sig(fb[y][x]) for y in range(10) for x in range(10))
rows = []
for f in sorted(glob.glob(REP + '/*.json')):
    d = json.load(open(f, encoding='utf-8')); s = d['info']['TeamNames'].index('abozten')
    m = d['rewards'][s] - d['rewards'][1 - s]
    ds = [dist(d['steps'][t][0]['observation'], s) for t in (24, 48, 72, 96, 120, 143, 200, 300)]
    rows.append((m, d['info']['TeamNames'][1 - s], ds))
for m, n, ds in sorted(rows):
    print('%8.0f %-20s %s' % (m, n[:20], ds))
