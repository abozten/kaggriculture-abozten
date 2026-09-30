"""Swap replay JSON for byte-exact zstd copies (~270x smaller); replaylib reads both forms.

    python -m replaylib.compact [DIR ...]              # default: the whole repo; each copy is checked, then the .json deleted
    python -m replaylib.compact --keep DIR ...         # compress, keep the .json too
    python -m replaylib.compact --restore DIR ...      # write the .json back (for old scripts that json.load replays)

Files matched: episode-*-replay.json. A copy replaces its original only after decompressing back to the same bytes;
the .zst keeps the original mtime, so slim caches stay fresh.
"""
import glob
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import replaylib as RL


def compact(p, keep=False):
    raw = open(p, 'rb').read()
    c = RL.compress(raw)
    if RL.decompress(c) != raw:
        raise RuntimeError(f'round trip mismatch: {p}')
    RL._write_atomic(p + RL.ZST, c, os.path.getmtime(p))
    if not keep:
        os.remove(p)
    return len(raw), len(c)


def restore(p):
    raw = RL.read_bytes(p)
    RL._write_atomic(p[:-len(RL.ZST)], raw, os.path.getmtime(p))
    return os.path.getsize(p), len(raw)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    keep, back = '--keep' in sys.argv, '--restore' in sys.argv
    pat = 'episode-*-replay.json' + (RL.ZST if back else '')
    files = sorted({p for d in (args or [RL.ROOT]) for p in glob.glob(os.path.join(d, '**', pat), recursive=True)})
    t0, done, a, b, errs = time.time(), 0, 0, 0, []

    def one(p):
        try:
            return restore(p) if back else compact(p, keep)
        except Exception as e:   # noqa: BLE001  (report and go on; the original is untouched)
            errs.append((p, repr(e)))
            return 0, 0
    with ThreadPoolExecutor(int(os.environ.get('RL_THREADS', 6))) as ex:
        for x, y in ex.map(one, files):
            done += 1; a += x; b += y
            if done % 100 == 0 or done == len(files):
                print(f'{time.ctime()} {done}/{len(files)} {a / 1e9:.2f} GB -> {b / 1e9:.3f} GB errors {len(errs)}', flush=True)
    for e in errs[:20]:
        print('ERROR', *e)
    print(f'{"restored" if back else "compacted"} {done - len(errs)} files in {time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
