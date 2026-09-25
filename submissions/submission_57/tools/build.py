#!/usr/bin/env python3
"""Build Submission 57 candidates: sub 54 (= submission_53 nr4 source) + sub 57 layers + overrides.

    python tools/build.py              # every variant -> build/<name>/main.py
    python tools/build.py NAME ...     # selected variants
    python tools/build.py --dist NAME  # NAME -> dist/main.py + dist/submission.tar.gz

Layer constants are read as globals at call time, so a trailing assignment overrides them.
Kaggle runs the last callable, which stays `agent`.
"""
from pathlib import Path
import ast, gzip, hashlib, io, sys, tarfile

ROOT = Path(__file__).resolve().parents[1]
SUB53 = ROOT.parent / "submission_53"
sys.path.insert(0, str(SUB53 / "tools"))
import build as _b53  # noqa: E402

HE = ROOT / "src" / "he_layer.py"
SP = ROOT / "src" / "sp_layer.py"

# name -> (layers, overrides)
VARIANTS = {
    # shed-pass delivery (src/sp_layer.py, outermost on nr4)
    'sp_s': ([SP], ""),
    'sp_c1': ([SP], "_SP_GATE = 'cap'\n"),
    'sp_c2': ([SP], "_SP_GATE = 'cap'\n_SP_MAX_PER_DAY = 2\n_SP_MAX_LAG = 2\n"),
    'sp_c1m': ([SP], "_SP_GATE = 'cap'\n_SP_ITEMS = ('MILK', 'WOOL', 'STRAWBERRY')\n"),
    # herd economics (src/he_layer.py). REFUTED 2026-09-25: every variant margin-negative (mirror supply externality).
    'he_s': ([HE], "_HE_BUY_GATE = ('SHEEP',)\n"),
    'he_c': ([HE], "_HE_BUY_GATE = ('COW',)\n"),
    'he_sc': ([HE], "_HE_BUY_GATE = ('SHEEP', 'COW')\n"),
    'he_rs': ([HE], "_HE_RETIRE = {'SHEEP': 10}\n"),
    'he_srs': ([HE], "_HE_BUY_GATE = ('SHEEP',)\n_HE_RETIRE = {'SHEEP': 10}\n"),
    'he_rc': ([HE], "_HE_RETIRE = {'COW': 30}\n"),
    'he_rps': ([HE], "_HE_RETIRE = {'SHEEP': 20}\n_HE_RETIRE_ANY_SHOPS = True\n"),
    'he_rpc': ([HE], "_HE_RETIRE = {'COW': 20}\n_HE_RETIRE_ANY_SHOPS = True\n"),
    'he_rpsc': ([HE], "_HE_RETIRE = {'SHEEP': 20, 'COW': 20}\n_HE_RETIRE_ANY_SHOPS = True\n"),
}


def source(name):
    layers, over = VARIANTS[name]
    code = _b53.source('nr4')
    for p in layers:
        code += "\n" + p.read_text(encoding="utf-8")
    return code + ("\n# ---- variant %s overrides ----\n%s" % (name, over) if over else "")


def write(name, out_dir):
    code = source(name)
    _b53.check(code)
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
