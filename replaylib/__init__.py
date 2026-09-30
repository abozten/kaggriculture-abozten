"""Fast, cached loading of Kaggriculture replay JSON for every analysis in the repo.

    import replaylib as RL                       # repo root on sys.path
    d = RL.load('scratch/x/episode-115302745-replay.json')     # slim: same dict minus most tile grids
    d = RL.load(115302745)                       # by episode id (searches the repo's replay folders)
    for path, d in RL.iter_load(paths): ...      # builds missing caches in parallel first
    d = RL.load(path, full=True)                 # every tile grid (orjson parse of the original)

A replay is ~30 MB and 93% of it is per-step tile grids, stored twice (both seats' observations carry the public
farms); json.load takes ~0.5 s. The slim copy (replaylib.cpp, a C++ streaming filter) keeps everything else
byte for byte but keeps `observation.farms[i].tiles` only in seat 0 at day boundaries (t % 24 in {0, 23}) and at the
last step (as pinned.py's weed spawns and end-of-game audits need). Seat 1's farms keep money/farmer/hands etc.
Slim copies live in %LOCALAPPDATA%/kaggriculture/replay_cache/<episode>.t<every>.json (outside OneDrive; override
with REPLAYLIB_CACHE), shared by every copy of the same episode.
Use full=True (or every=1) when an analysis needs tiles at every step.
"""
import ctypes
import glob
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# outside OneDrive by default: a synced cache would upload every slim copy
CACHE = os.environ.get('REPLAYLIB_CACHE') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                                                          'kaggriculture', 'replay_cache')
EVERY = 24

try:
    import orjson as _json

    def _loads(b):
        return _json.loads(b)
except ImportError:  # pragma: no cover
    import json as _json

    def _loads(b):
        return _json.loads(b)

_DLL = None


def _dll():
    global _DLL
    if _DLL is None:
        p = os.path.join(HERE, 'replaylib.dll')
        if not os.path.exists(p):
            raise FileNotFoundError(f'{p} missing: run bash replaylib/build.sh')
        d = ctypes.CDLL(p)
        d.rl_slim.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        d.rl_slim.restype = ctypes.c_int
        d.rl_slim_many.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_char_p), ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
        d.rl_slim_many.restype = ctypes.c_int
        _DLL = d
    return _DLL


def episode_id(path):
    m = re.search(r'episode-(\d+)', os.path.basename(str(path)))
    return int(m.group(1)) if m else None


_INDEX = None


def find(ep):
    """path of episode-<ep>-replay.json anywhere under the repo (first match; index built once per process)"""
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for p in glob.glob(os.path.join(ROOT, '**', 'episode-*-replay.json'), recursive=True):
            _INDEX.setdefault(episode_id(p), p)
    if int(ep) not in _INDEX:
        raise FileNotFoundError(f'episode {ep} not found under {ROOT}')
    return _INDEX[int(ep)]


def _src(x):
    return find(x) if isinstance(x, int) or (isinstance(x, str) and x.isdigit()) else os.fspath(x)


def cache_path(src, every=EVERY):
    ep = episode_id(src)
    name = f'{ep}.t{every}.json' if ep is not None else os.path.basename(src).replace('.json', f'.t{every}.json')
    return os.path.join(CACHE, name)


def _fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)


def slim_many(srcs, every=EVERY, threads=None):
    """build missing / stale slim copies in parallel; returns their cache paths (same order)"""
    srcs = [_src(s) for s in srcs]
    dsts = [cache_path(s, every) for s in srcs]
    todo = [(s, d) for s, d in zip(srcs, dsts) if not _fresh(s, d)]
    if todo:
        os.makedirs(CACHE, exist_ok=True)
        n = len(todo)
        a = (ctypes.c_char_p * n)(*[os.fsencode(s) for s, _ in todo])
        b = (ctypes.c_char_p * n)(*[os.fsencode(d) for _, d in todo])
        codes = (ctypes.c_int * n)()
        threads = threads or min(n, os.cpu_count() or 4)
        fails = _dll().rl_slim_many(a, b, n, every, threads, codes)
        if fails:
            bad = [(todo[i][0], codes[i]) for i in range(n) if codes[i]]
            raise RuntimeError(f'replaylib: {fails} failed (1 read, 2 parse, 3 write): {bad[:5]}')
    return dsts


def load(x, full=False, every=EVERY):
    """replay dict from a path or an episode id; slim (cached) unless full=True"""
    src = _src(x)
    if full:
        with open(src, 'rb') as f:
            return _loads(f.read())
    dst = slim_many([src], every)[0]
    with open(dst, 'rb') as f:
        return _loads(f.read())


def iter_load(xs, full=False, every=EVERY, threads=None):
    """yield (source path, replay dict); slim caches are built for all of xs in one parallel pass first"""
    srcs = [_src(x) for x in xs]
    if full:
        for s in srcs:
            with open(s, 'rb') as f:
                yield s, _loads(f.read())
        return
    for s, d in zip(srcs, slim_many(srcs, every, threads)):
        with open(d, 'rb') as f:
            yield s, _loads(f.read())
