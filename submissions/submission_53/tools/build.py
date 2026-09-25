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
SO = ROOT / "src" / "so_layer.py"

# name -> overrides. sub53: the submitted build (sub 50 + PX). nr4: + src/nr_layer.py (outermost).
# The nr1-nr3 layer variants (DROP-and-sell, floor clip, idle use) were measured and removed.
VARIANTS = {
    'sub53': '',
    'px5_gate4': '',
    'nr4': '',
    # 2026-09-25 ladder audit: clones front-run our milk late (days 22+ they sell first 2.5x as often);
    # the armed dump covers strawberry and wool only. nr4m: + milk in the armed dump. Refuted (gauntlet -$72).
    'nr4m': "_PX_ITEMS = ('STRAWBERRY', 'WOOL', 'MILK')\n",
    # 2026-09-25: SELL slot order (src/so_layer.py, outermost) on top of nr4. Both refuted (~-$200 margin).
    'so_s': "_SO_MODE = 'static'\n",
    'so_r': "_SO_MODE = 'rival'\n",
    # 2026-09-25 field study: deliver premium harvests early (src/dd_layer.py, outermost, on nr4).
    # Gated version +$105 +- 85 margin (n=36); dd1 = dd2 = dd1w. Labor-saturated tape; not shipped.
    'dd1': '',
    'dd2': "_DD_DMAX = 2\n",
    'dd1w': "_DD_ITEMS = ('WOOL', 'MILK')\n",
    # courier hand (src/ch_layer.py, outermost, on nr4): pre-harvest milk/wool at dawn, PLACE at the shed.
    # REFUTED: every variant negative, worse with more hires (ch10 -$1.4k, chT6 -$0.1k margin; n=64).
    'ch10': '',
    'ch6': "_KU_VPU = 6.0\n",
    'ch16': "_KU_VPU = 16.0\n",
    'chS': "_KU_ITEMS = ('MILK', 'WOOL', 'STRAWBERRY')\n",
    'chT': "_KU_TRUE_COST = True\n",
    'chT6': "_KU_TRUE_COST = True\n_KU_VPU = 6.0\n",
}
WITH_NR = {'nr4', 'nr4m', 'so_s', 'so_r', 'dd1', 'dd2', 'dd1w', 'ch10', 'ch6', 'ch16', 'chS', 'chT', 'chT6'}
WITH_SO = {'so_s', 'so_r'}
WITH_DD = {'dd1', 'dd2', 'dd1w'}
DD = ROOT / "src" / "dd_layer.py"
WITH_CH = {'ch10', 'ch6', 'ch16', 'chS', 'chT', 'chT6'}
CH = ROOT / "src" / "ch_layer.py"


def source(name):
    base = BASE.read_text(encoding="utf-8").replace("\r\n", "\n")
    layer = LAYER.read_text(encoding="utf-8")
    if name in WITH_NR:
        layer += "\n" + NR.read_text(encoding="utf-8")
    if name in WITH_SO:
        layer += "\n" + SO.read_text(encoding="utf-8")
    if name in WITH_DD:
        layer += "\n" + DD.read_text(encoding="utf-8")
    if name in WITH_CH:
        layer += "\n" + CH.read_text(encoding="utf-8")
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
