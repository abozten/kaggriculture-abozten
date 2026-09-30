#!/usr/bin/env python3
"""Replay a recorded world with one seat pinned to its recorded actions, and our agent in the other.
SLOW: runs the clone nets in numpy on CPU, ~95 s per game (200 games ~45 min on 11 procs). For sub 67 builds use
submissions/submission_67/tools/bpin.py instead: same pinning inside bgauntlet's batched GPU workers, 8 games in 32 s
(parity with the record 6/8; misses are the usual torch-vs-numpy near-tie flips, so compare variants to a batched control).

    python submissions/submission_60/tools/pinned.py EP VARIANT [VARIANT ...]     (sub 58 official episodes)

The real engine couples shops to both farms' empty tiles (one daily RNG: farm 0 weeds, farm 1
weeds, then the shop draw). A different plan of ours would redraw every later shop and the rival's
weeds, and the rival's recorded actions (a reaction to those shops) would stop making sense. Here:
  * shops come from the replay's recorded list;
  * the rival's weeds are the recorded spawns (WEED at the end-of-day step on a tile that was empty
    the step before);
  * our weeds come from the real stream as the engine would draw them.
With sub 58 in its own recorded seat this reproduces the official result to the dollar.
VARIANT: 'base' (submission_58/dist/main.py), a submission_60 or submission_58 build name, or a path.
The rival's action stream is open loop: it cannot react to what we do differently (prices it sees,
cash it has). Compare our variants with each other on the same world, not with the record.
"""
import contextlib, io, json, os, pickle, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
REP = os.path.join(ROOT, 'submissions', 'submission_58', 'runs', 'official_replays')

_CODE = {}
_REPLAY = {}


def agent_path(v):
    if os.path.isfile(v):
        return v
    if v == 'base':
        return os.path.join(ROOT, 'submissions', 'submission_58', 'dist', 'main.py')
    for d in ('submission_60', 'submission_58'):
        p = os.path.join(ROOT, 'submissions', d, 'build', v, 'main.py')
        if os.path.isfile(p):
            return p
    raise FileNotFoundError(v)


def load(v):
    p = agent_path(v)
    if p not in _CODE:
        _CODE[p] = compile(open(p, encoding='utf-8').read(), p, 'exec')
    ns = {'__name__': '__agent__'}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(_CODE[p], ns)
    return ns['agent']


def world_of(path, rival):
    """(seed, shops, rival actions, rival weed spawns by day) from a replay file."""
    key = (path, rival)
    if key not in _REPLAY:
        d = json.load(open(path, encoding='utf-8'))
        st = d['steps']
        spawns = {}
        for t in range(24, len(st), 24):
            a, b = st[t - 1][0]['observation']['farms'][rival]['tiles'], st[t][0]['observation']['farms'][rival]['tiles']
            spawns[t // 24 - 1] = [(x, y) for y in range(len(b)) for x in range(len(b)) if a[y][x] is None
                                   and isinstance(b[y][x], dict) and b[y][x].get('kind') == 'WEED']
        _REPLAY.clear()
        _REPLAY[key] = dict(seed=d['info']['seed'], shops=st[-1][0]['observation']['town']['unlocked_shops'],
                            actions=[st[t][rival].get('action') for t in range(len(st))], spawns=spawns,
                            names=d['info']['TeamNames'], rewards=d['rewards'])
    return _REPLAY[key]


def patch(K, ctx):
    if not hasattr(K, '_s60_orig_spawn'):
        K._s60_orig_spawn = K._spawn_weeds
        K._s60_orig_eod = K._end_of_day
    orig_spawn = K._s60_orig_spawn

    def eod(state, env, day):
        obs0 = state[0].observation
        calls = [0]

        def pinned_spawn(farm, board_size, weed_chance, rng):
            pid = calls[0]; calls[0] += 1
            if pid == ctx['us']:
                return orig_spawn(farm, board_size, weed_chance, rng)
            for _ in range(sum(farm['tiles'][y][x] is None for y in range(board_size) for x in range(board_size))):
                rng.random()                   # keep the stream where the engine would have it
            for x, y in ctx['spawns'].get(day, ()):
                if farm['tiles'][y][x] is None:
                    farm['tiles'][y][x] = {'kind': 'WEED'}

        k = len(obs0.town['unlocked_shops'])
        K._spawn_weeds = pinned_spawn
        try:
            K._s60_orig_eod(state, env, day)
        finally:
            K._spawn_weeds = orig_spawn
        sh = obs0.town['unlocked_shops']
        if len(sh) > k:
            sh[k] = ctx['shops'][k]
    K._end_of_day = eod


def run(path, us, variant):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    rival = 1 - us
    w = world_of(path, rival)
    ctx = dict(us=us, shops=w['shops'], spawns=w['spawns'])
    patch(K, ctx)
    ag = load(variant)
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        state, env = fastsim.new_state(w['seed'], 720)
        for t in range(1, 720):
            state[us].action = ag(pickle.loads(pickle.dumps(fastsim.agent_view(state, us), pickle.HIGHEST_PROTOCOL)))
            state[rival].action = w['actions'][t]
            K.interpreter(state, env); state[0].observation.step = t
    o = state[0].observation
    m = [o.farms[i]['money'] for i in (0, 1)]
    return dict(variant=variant, us=us, rival=w['names'][rival], m=m, margin=m[us] - m[rival], own=m[us],
                rival_money=m[rival], rec_margin=w['rewards'][us] - w['rewards'][rival],
                shops_ok=list(o.town['unlocked_shops']) == w['shops'], secs=round(time.time() - t0, 1))


def official(ep):
    path = f'{REP}/episode-{ep}-replay.json'
    names = json.load(open(path, encoding='utf-8'))['info']['TeamNames']
    return path, names.index('abozten')


if __name__ == '__main__':
    path, us = official(int(sys.argv[1]))
    for v in sys.argv[2:] or ['base']:
        r = run(path, us, v)
        r['exact'] = r['margin'] == r['rec_margin']
        print(json.dumps(r), flush=True)
