#!/usr/bin/env python3
"""Build Submission 50: Herd-Safe v3 base + our Sub39 pump/MPC tail.

Variants (selected by the external gauntlet, never by duels against our own lineage):
    hs      herd-safe v3 unchanged (control)
    hs39    herd-safe v3 + Sub39 wheat pump + MPC sale controller
    hs39np  herd-safe v3 + Sub39 MPC sale controller, pump disabled

    python tools/build_submission.py [variant ...]   # default: hs39 -> dist/
    python tools/build_submission.py --variants      # all variants -> build/<variant>/main.py
"""
from pathlib import Path
import ast
import gzip
import hashlib
import io
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DEFAULT = "hs39"

GRAFT = (
    "\n\n# ===========================================================================\n"
    "# SUBMISSION 50: Sub39 pump + MPC layered over Herd-Safe v3 (Apache-2.0 base,\n"
    "# see NOTICE.txt). The Sub39 tail wraps `agent`, so bind it to the real entry\n"
    "# point -- the last callable, which is what Kaggle runs.\n"
    "# ===========================================================================\n"
    "agent = herdsafe_forecast_agent\n\n"
)
NO_PUMP = "\n_PUMP_FROM = 10 ** 9  # Sub50 hs39np: pump disabled, MPC sale controller kept\n"


def source(variant: str) -> str:
    base = (SRC / "herd_safe_v3_base.py").read_text(encoding="utf-8").replace("\r\n", "\n")
    if variant == "hs":
        return base
    tail = (SRC / "sub39_tail.py").read_text(encoding="utf-8")
    marker = "_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 144, 710, 90\n"
    if marker not in tail:
        raise RuntimeError("pump constants not found in sub39 tail")
    if variant == "hs39np":
        tail = tail.replace(marker, marker + NO_PUMP, 1)
    elif variant != "hs39":
        raise ValueError(variant)
    return base + GRAFT + tail + "\n"


def check(code: str, expect: str) -> None:
    ast.parse(code)
    from kaggle_environments.agent import get_last_callable
    fn = get_last_callable(code)
    if fn is None or fn.__name__ != expect:
        raise RuntimeError(f"last callable is {getattr(fn, '__name__', None)!r}, expected {expect!r}")


def write(variant: str, out_dir: Path) -> Path:
    code = source(variant)
    check(code, "herdsafe_forecast_agent" if variant == "hs" else "agent")
    out_dir.mkdir(parents=True, exist_ok=True)
    main = out_dir / "main.py"
    main.write_text(code, encoding="utf-8")
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for name, data in (("main.py", main.read_bytes()),
                           ("LICENSE.txt", (SRC / "LICENSE.txt").read_bytes()),
                           ("NOTICE.txt", (SRC / "NOTICE.txt").read_bytes())):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
    (out_dir / "submission.tar.gz").write_bytes(gzip.compress(raw.getvalue(), mtime=0))
    print(variant, main, "sha256", hashlib.sha256(main.read_bytes()).hexdigest(), "bytes", main.stat().st_size)
    return main


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--variants"]:
        for v in ("hs", "hs39", "hs39np"):
            write(v, ROOT / "build" / v)
    else:
        write(args[0] if args else DEFAULT, ROOT / "dist")
