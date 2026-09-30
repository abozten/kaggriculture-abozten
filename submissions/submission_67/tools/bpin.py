"""Batched GPU pinned-replay bench: our build vs the rival's recorded tape in real ladder worlds.

    python submissions/submission_67/tools/bpin.py OUT.jsonl REPLAY_DIR EPS(comma|file) VARIANTS(comma) [procs=4] [threads=12]

Same world pinning as submission_60/tools/pinned.py (recorded shops, the rival's recorded weed spawns, our weeds
from the real RNG stream; whyb reproduces its official games to the dollar), run inside bgauntlet's workers so the
clone nets batch on the GPU. VARIANTS are build names (s67_ prefix optional). Rows: a=variant, b='tape', seed=ep.
The rival is open loop: compare variants with each other on the same world, not with the record.
"""
import json, os, pickle, sys, threading, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'), ROOT]
import bgauntlet as BG  # noqa: E402

_TLS = threading.local()
_WORLDS = {}


def world(path):
    if path not in _WORLDS:
        import replaylib   # slim cache keeps seat 0 tiles at t % 24 in {0, 23}: all the spawn diff needs
        d = replaylib.load(path)
        st, names = d['steps'], d['info']['TeamNames']
        us = names.index(os.environ.get('BPIN_TEAM', 'abozten')) if 'BPIN_SEATMAP' not in os.environ else None
        if us is None:   # BPIN_SEATMAP: json {ep: {"seat_us": i}} -- a per-episode seat (e.g. opposite a top team)
            sm = json.load(open(os.environ['BPIN_SEATMAP'], encoding='utf-8'))
            us = int(sm[str(d['info']['EpisodeId'])]['seat_us'])
        rival = 1 - us   # BPIN_TEAM: sit in another team's seat
        spawns = {}
        for t in range(24, len(st), 24):
            a, b = st[t - 1][0]['observation']['farms'][rival]['tiles'], st[t][0]['observation']['farms'][rival]['tiles']
            spawns[t // 24 - 1] = [(x, y) for y in range(len(b)) for x in range(len(b)) if a[y][x] is None
                                   and isinstance(b[y][x], dict) and b[y][x].get('kind') == 'WEED']
        _WORLDS[path] = dict(seed=d['info']['seed'], us=us, shops=st[-1][0]['observation']['town']['unlocked_shops'],
                             actions=[st[t][rival].get('action') for t in range(len(st))], spawns=spawns,
                             rec=d['rewards'][us] - d['rewards'][rival], rival=names[rival])
    return _WORLDS[path]


def patch():
    """thread-safe version of pinned.patch: the pinned context lives in a thread-local set by each game"""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, '_bpin', False):
        return
    orig_spawn, orig_eod = K._spawn_weeds, K._end_of_day

    def spawn(farm, board_size, weed_chance, rng):
        ctx = getattr(_TLS, 'ctx', None)
        if ctx is None:
            return orig_spawn(farm, board_size, weed_chance, rng)
        pid = ctx['calls']; ctx['calls'] += 1
        if pid == ctx['us']:
            return orig_spawn(farm, board_size, weed_chance, rng)
        for _ in range(sum(farm['tiles'][y][x] is None for y in range(board_size) for x in range(board_size))):
            rng.random()                   # keep the stream where the engine would have it
        for x, y in ctx['spawns'].get(ctx['day'], ()):
            if farm['tiles'][y][x] is None:
                farm['tiles'][y][x] = {'kind': 'WEED'}

    def eod(state, env, day):
        ctx = getattr(_TLS, 'ctx', None)
        if ctx is None:
            return orig_eod(state, env, day)
        sh = state[0].observation.town['unlocked_shops']
        k = len(sh)
        ctx['calls'], ctx['day'] = 0, day
        orig_eod(state, env, day)
        if len(sh) > k:
            sh[k] = ctx['shops'][k]

    K._spawn_weeds, K._end_of_day, K._bpin = spawn, eod, True


def _play(job, batcher):
    """bgauntlet._play replacement: job = (variant, replay path, ep)"""
    name, path, ep = job
    t0 = time.time()
    try:
        import fastsim
        from kaggle_environments.envs.kaggriculture import kaggriculture as K
        w = world(path)
        us, rival = w['us'], 1 - w['us']
        with BG._LOAD:
            ag = BG.GF._agent(name)
        ns = ag.__globals__
        if 'WEIGHTS' in ns and '_NET' in ns and not os.environ.get('BG_NUMPY'):
            ns['_NET'] = BG.Stub(batcher, name, ns['WEIGHTS'])
            BG.stub_members(ns, batcher, name)
        _TLS.ctx = dict(us=us, shops=w['shops'], spawns=w['spawns'], calls=0, day=0)
        state, env = fastsim.new_state(w['seed'], 720)
        for t in range(1, 720):
            state[us].action = ag(pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL)))
            state[rival].action = w['actions'][t]
            K.interpreter(state, env); state[0].observation.step = t
        _TLS.ctx = None
        o = state[0].observation
        m = [o.farms[i]['money'] for i in (0, 1)]
        margin = m[us] - m[rival]
        return dict(a=name, b='tape', seed=ep, m=m, us=us, margin=margin, rec_margin=w['rec'], exact=margin == w['rec'],
                    rival=w['rival'], shops_ok=list(o.town['unlocked_shops']) == w['shops'], secs=round(time.time() - t0, 1))
    except Exception:
        _TLS.ctx = None
        return dict(a=name, b='tape', seed=ep, error=traceback.format_exc()[-800:])


def init():
    """runs first in every bgauntlet worker process"""
    patch()
    BG._play = _play


def main():
    out, rdir, eps, vs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(',')
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    threads = int(sys.argv[6]) if len(sys.argv) > 6 else 12
    vs = [v if v.startswith('s67_') else 's67_' + v for v in vs]
    eps = [int(x) for x in (open(eps).read().split() if os.path.isfile(eps) else eps.split(','))]
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line)
            if 'error' not in r:
                done.add((r['a'], r['seed']))
    if rdir == 'find':   # resolve every episode anywhere in the repo
        import replaylib
        path = lambda e: os.path.abspath(str(replaylib.find(e)))
    else:
        path = lambda e: os.path.abspath(os.path.join(rdir, f'episode-{e}-replay.json'))
    jobs = [(v, path(e), e) for e in eps for v in vs if (v, e) not in done]
    BG.run_jobs(jobs, out, procs, threads, ' pinned', init='bpin:init')


if __name__ == '__main__':
    main()
