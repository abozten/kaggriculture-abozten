"""Do the top teams replay our route tapes? Per seat: best-matching route in our library and the
fraction of unit ops (farmer + hands, position-free) equal to it per 2-day block, plus first divergence.

    python tools/tape_match.py REPLAY_DIR [TEAM_SUBSTRING] [max_games_per_team=3]
"""
import collections, contextlib, glob, io, json, os, sys
sys.stdout.reconfigure(encoding='utf-8')
DIR = sys.argv[1]; TEAM = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != '-' else None
MAXG = int(sys.argv[3]) if len(sys.argv) > 3 else 3
g = {}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(open('dist/main.py', encoding='utf-8').read(), 'dist/main.py', 'exec'), g)
R = g['_ROUTES']
man = json.load(open(os.path.join(DIR, 'manifest.json'), encoding='utf-8'))


def units(a):
    if not isinstance(a, dict):
        return []
    return [tuple(u) if u else ('PASS',) for u in [a.get('farmer')] + list(a.get('hands') or [])]


def match(tape, acts, lo, hi):
    same = tot = 0
    for t in range(lo, min(hi, len(acts))):
        mine, theirs = units(tape[t]) if t < len(tape) else [], acts[t]
        n = max(len(mine), len(theirs))
        tot += n
        same += sum(1 for i in range(min(len(mine), len(theirs))) if mine[i] == theirs[i])
    return same / max(1, tot)


seen = collections.Counter()
for p in sorted(glob.glob(os.path.join(DIR, 'episode-*-replay.json'))):
    r = json.load(open(p, encoding='utf-8'))
    names = r['info']['TeamNames']; st = r['steps']
    for k, t in enumerate(names):
        if t not in man or (TEAM and TEAM not in t) or seen[t] >= MAXG:
            continue
        seen[t] += 1
        acts = [units(st[i + 1][k].get('action') or {}) for i in range(len(st) - 1)]   # action taken at obs step i
        best = max(R, key=lambda rid: match(R[rid], acts, 144, 264))
        blocks = [round(match(R[best], acts, d * 24, (d + 2) * 24), 2) for d in range(0, 30, 2)]
        first = next((i for i in range(1, len(acts)) if i < len(R[best]) and units(R[best][i]) != acts[i]), None)
        print(f'{t[:16]:16s} route {best:>4}  first diff step {first}  match by 2-day block {blocks}')
