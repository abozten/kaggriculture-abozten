"""Non-clone gate signal on sub 58's official games: rival vs our layout at step 143, weeds ignored."""
import glob, json, os, sys
def sig(t):
    if t is None or (isinstance(t, dict) and t.get('kind') == 'WEED'):
        return None
    return 'L' if t == 'LOCKED' else (t.get('kind'), t.get('crop') or t.get('animal'))
def dist(farms, a, b):
    ta, tb = farms[a]['tiles'], farms[b]['tiles']
    return sum(sig(ta[y][x]) != sig(tb[y][x]) for y in range(10) for x in range(10))
if __name__ == '__main__':
    fs = sorted(glob.glob('../submission_58/runs/official_replays/*.json') + glob.glob('runs/official58/*.json'))
    rows = []
    for f in fs:
        d = json.load(open(f, encoding='utf-8')); s = d['info']['TeamNames'].index('abozten')
        st = d['steps']
        rows.append(dict(ep=int(os.path.basename(f).split('-')[1]), path=os.path.abspath(f), us=s, opp=d['info']['TeamNames'][1 - s],
                         margin=d['rewards'][s] - d['rewards'][1 - s], d=[dist(st[t][0]['observation']['farms'], s, 1 - s) for t in (24, 72, 120, 143)],
                         status=[x['status'] for x in st[-1]]))
    json.dump(rows, open('runs/official58_index.json', 'w', encoding='utf-8'), ensure_ascii=False)
    nc = [r for r in rows if r['d'][3] >= 4]
    print('games', len(rows), 'wins', sum(r['margin'] > 0 for r in rows), 'non-clone', len(nc), 'nc wins', sum(r['margin'] > 0 for r in nc))
    for r in sorted(rows, key=lambda r: r['margin']):
        if r['d'][3] >= 1 or r['d'][2] >= 1:
            print('%8.0f %-22s %s' % (r['margin'], r['opp'][:22], r['d']))
