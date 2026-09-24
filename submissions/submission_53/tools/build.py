#!/usr/bin/env python3
"""Build Submission 53 candidates: sub 50 dist/main.py + src/px_layer.py + constant overrides.

    python tools/build.py              # every variant -> build/<name>/main.py
    python tools/build.py NAME ...     # selected variants
    python tools/build.py --dist NAME  # NAME -> dist/main.py + dist/submission.tar.gz

The PX constants are read as globals at call time, so a trailing assignment overrides them;
Kaggle runs the last callable, which stays `agent`.
"""
from pathlib import Path
import ast, gzip, hashlib, io, sys, tarfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "submission_50" / "dist" / "main.py"
LAYER = ROOT / "src" / "px_layer.py"
NR = ROOT / "src" / "nr_layer.py"

# name -> overrides. sub53: the submitted build (sub 50 + PX). nr4: + src/nr_layer.py (outermost).
# The nr1-nr3 layer variants (DROP-and-sell, floor clip, idle use) were measured and removed.
VARIANTS = {
    'sub53': '',
    'px5_gate4': '',
    'nr4': '',
}
WITH_NR = {'nr4'}


def source(name):
    base = BASE.read_text(encoding="utf-8").replace("\r\n", "\n")
    layer = LAYER.read_text(encoding="utf-8")
    if name in WITH_NR:
        layer += "\n" + NR.read_text(encoding="utf-8")
    over = VARIANTS[name]
    return base + "\n" + layer + ("\n# ---- variant %s overrides ----\n%s" % (name, over) if over else "")


def check(code):
    ast.parse(code)
    from kaggle_environments.agent import get_last_callable
    fn = get_last_callable(code)
    if fn is None or fn.__name__ != "agent" or "_PX_PARENT" not in fn.__globals__:
        raise RuntimeError("last callable is not the PX agent")


def write(name, out_dir):
    code = source(name)
    check(code)
    out_dir.mkdir(parents=True, exist_ok=True)
    main = out_dir / "main.py"
    main.write_text(code, encoding="utf-8")
    print(name, main, "sha256", hashlib.sha256(main.read_bytes()).hexdigest()[:16], "bytes", main.stat().st_size)
    return main


def dist(name):
    main = write(name, ROOT / "dist")
    src50 = ROOT.parent / "submission_50" / "src"
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for fn, data in (("main.py", main.read_bytes()),
                         ("LICENSE.txt", (src50 / "LICENSE.txt").read_bytes()),
                         ("NOTICE.txt", (src50 / "NOTICE.txt").read_bytes())):
            info = tarfile.TarInfo(fn); info.size = len(data); info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
    (ROOT / "dist" / "submission.tar.gz").write_bytes(gzip.compress(raw.getvalue(), mtime=0))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--dist"]:
        dist(a[1])
    else:
        for n in (a or list(VARIANTS)):
            write(n, ROOT / "build" / n)
