"""Side-by-side daily state: DSM recorded vs clone, in one recorded world (open-loop opponent).
    python submissions/submission_67/tools/fidday.py BUILD EP [days=12]"""
import collections, contextlib, gzip, io, json, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools')); sys.path.insert(0, ROOT)
import fastsim, gauntlet_fast as GF
from kaggle_environments.envs.kaggriculture import kaggriculture as K

def run(build, tape, days):
    s = tape['dsm_seat'] if isinstance(tape['dsm_seat'], int) else tape['dsm_seat'][0]
    acts = tape['actions']; ag = GF._agent(build) if build else None
    state, env = fastsim.new_state(tape['seed'], 720); out = []; mk = collections.Counter()
    for t in range(1, 24 * days):
        if ag:
            with contextlib.redirect_stdout(io.StringIO()):
                state[s].action = ag(pickle.loads(pickle.dumps(fastsim.agent_view(state, s))))
        else:
            state[s].action = acts[t][s] or {}
        for o in state[s].action.get('market') or []:
            if o and o[0] != 'SELL': mk[o[0] + ' ' + (o[1] if len(o) > 1 else '')] += (o[2] if len(o) > 2 else 1)
        state[1 - s].action = acts[t][1 - s] or {}
        K.interpreter(state, env); state[0].observation.step = t
        if t % 24 == 23:
            f = state[0].observation.farms[s]; comp = collections.Counter()
            for row in f['tiles']:
                for x in row:
                    if x not in (None, 'LOCKED'): comp[(x.get('crop') or x.get('animal') or x['kind'])[:4]] += 1
            sh = {k: v for k, v in state[s].observation.private['shed'].items() if v}
            out.append('$%-6d q%d %s | %s | %s' % (f['money'], len(f['unlocked_quadrants']), dict(sorted(comp.items())), sh, dict(mk)))
            mk.clear()
    return out

build, ep = sys.argv[1], int(sys.argv[2]); days = int(sys.argv[3]) if len(sys.argv) > 3 else 12
tape = json.load(gzip.open(os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes', '%d.json.gz' % ep), 'rt'))
with contextlib.redirect_stderr(io.StringIO()):
    a, b = run(None, tape, days), run(build, tape, days)
for d, (x, y) in enumerate(zip(a, b)):
    print('d%02d DSM   %s\n    clone %s' % (d, x, y))
