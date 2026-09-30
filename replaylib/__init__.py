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
Slim copies live in %LOCALAPPDATA%/kaggriculture/replay_cache/<episode>.t<every>.json.zst (outside OneDrive; override
with REPLAYLIB_CACHE), shared by every copy of the same episode.
Use full=True (or every=1) when an analysis needs tiles at every step.

Compact storage: `python -m replaylib.compact [DIR ...]` swaps each episode-*-replay.json for a byte-exact zstd copy
(<name>.json.zst, ~270x smaller: consecutive steps repeat the tile grids, which long-distance matching removes).
Every function here takes either form, and an old .json path still resolves once only its .zst is left.
RL.read_bytes(path) gives the original bytes for code that parses replays itself.
"""
import ctypes
import glob
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# outside OneDrive by default: a synced cache would upload every slim copy
CACHE = os.environ.get('REPLAYLIB_CACHE') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                                                          'kaggriculture', 'replay_cache')
EVERY = 24
ZST = '.zst'
ZLEVEL = 9          # level 9 + long-distance matching: ~0.13 MB per 34 MB replay, ~0.1 s; level 19 buys 25% for 30x the time
CHUNK = 32          # .zst sources are unpacked to temp files (~34 MB each) for the C++ filter, this many at a time

try:
    import orjson as _json

    def _loads(b):
        return _json.loads(b)
except ImportError:  # pragma: no cover
    import json as _json

    def _loads(b):
        return _json.loads(b)

def compress(raw):
    import zstandard as Z
    prm = Z.ZstdCompressionParameters.from_level(ZLEVEL, window_log=27, enable_ldm=True, write_checksum=True)
    return Z.ZstdCompressor(compression_params=prm).compress(raw)


def decompress(b):
    import zstandard as Z
    return Z.ZstdDecompressor().decompress(b)


def read_bytes(path):
    """the original replay bytes, from a .json or its .json.zst"""
    path = os.fspath(path)
    with open(path, 'rb') as f:
        b = f.read()
    return decompress(b) if path.endswith(ZST) else b


def _write_atomic(path, b, mtime=None):
    tmp = f'{path}.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'wb') as f:
        f.write(b)
    if mtime is not None:
        os.utime(tmp, (mtime, mtime))
    os.replace(tmp, path)   # readers in other processes never see a half-written file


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
    """path of episode-<ep>-replay.json(.zst) anywhere under the repo (first match; index built once per process)"""
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for pat in ('episode-*-replay.json', 'episode-*-replay.json' + ZST):
            for p in glob.glob(os.path.join(ROOT, '**', pat), recursive=True):
                _INDEX.setdefault(episode_id(p), p)
    if int(ep) not in _INDEX:
        raise FileNotFoundError(f'episode {ep} not found under {ROOT}')
    return _INDEX[int(ep)]


def _src(x):
    s = find(x) if isinstance(x, int) or (isinstance(x, str) and x.isdigit()) else os.fspath(x)
    if not s.endswith(ZST) and not os.path.exists(s) and os.path.exists(s + ZST):
        s += ZST   # an old .json path whose file was compacted
    return s


def cache_path(src, every=EVERY):
    ep = episode_id(src)
    base = os.path.basename(src)[:-len(ZST)] if src.endswith(ZST) else os.path.basename(src)
    name = f'{ep}.t{every}.json' if ep is not None else base.replace('.json', f'.t{every}.json')
    return os.path.join(CACHE, name + ZST)


def _fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)


def _slim_chunk(todo, every, threads):
    tag = f'{os.getpid()}.{threading.get_ident()}'
    jobs = []   # (src, dst, C++ input, C++ output, legacy uncompressed cache or None)
    for k, (s, d) in enumerate(todo):
        legacy = d[:-len(ZST)]   # pre-.zst caches: fresh ones are recompressed, not rebuilt
        if _fresh(s, legacy):
            jobs.append((s, d, None, legacy, legacy))
        else:
            inp = os.path.join(CACHE, f'.in.{tag}.{k}.json') if s.endswith(ZST) else s
            jobs.append((s, d, inp, f'{d[:-len(ZST)]}.{tag}.out', None))
    with ThreadPoolExecutor(threads) as ex:   # zstd releases the GIL
        list(ex.map(lambda j: _write_atomic(j[2], read_bytes(j[0])), [j for j in jobs if j[2] and j[2] != j[0]]))
        run = [j for j in jobs if j[2]]
        if run:
            n = len(run)
            a = (ctypes.c_char_p * n)(*[os.fsencode(j[2]) for j in run])
            b = (ctypes.c_char_p * n)(*[os.fsencode(j[3]) for j in run])
            codes = (ctypes.c_int * n)()
            fails = _dll().rl_slim_many(a, b, n, every, min(n, threads), codes)
            for j in run:
                if j[2] != j[0] and os.path.exists(j[2]):
                    os.remove(j[2])
            if fails:
                bad = [(run[i][0], codes[i]) for i in range(n) if codes[i]]
                raise RuntimeError(f'replaylib: {fails} failed (1 read, 2 parse, 3 write): {bad[:5]}')

        def pack(j):
            with open(j[3], 'rb') as f:
                _write_atomic(j[1], compress(f.read()))
            os.remove(j[3])
        list(ex.map(pack, jobs))


def slim_many(srcs, every=EVERY, threads=None):
    """build missing / stale slim copies in parallel; returns their cache paths (same order)"""
    srcs = [_src(s) for s in srcs]
    dsts = [cache_path(s, every) for s in srcs]
    todo = list({d: (s, d) for s, d in zip(srcs, dsts) if not _fresh(s, d)}.values())
    if todo:
        os.makedirs(CACHE, exist_ok=True)
        threads = threads or min(len(todo), os.cpu_count() or 4)
        for i in range(0, len(todo), CHUNK):
            _slim_chunk(todo[i:i + CHUNK], every, threads)
    return dsts


def load(x, full=False, every=EVERY):
    """replay dict from a path or an episode id; slim (cached) unless full=True"""
    src = _src(x)
    if full:
        return _loads(read_bytes(src))
    return _loads(read_bytes(slim_many([src], every)[0]))


def iter_load(xs, full=False, every=EVERY, threads=None):
    """yield (source path, replay dict); slim caches are built for all of xs in one parallel pass first"""
    srcs = [_src(x) for x in xs]
    if full:
        for s in srcs:
            yield s, _loads(read_bytes(s))
        return
    for s, d in zip(srcs, slim_many(srcs, every, threads)):
        yield s, _loads(read_bytes(d))
