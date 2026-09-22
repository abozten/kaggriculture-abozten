#!/usr/bin/env python3
"""Build a self-contained Kaggle main.py and submission.tar.gz."""

import ast
import gzip
import hashlib
import io
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "kaggriculture"
DIST = ROOT / "dist"
MODULES = (
    "bootstrap", "economics", "reserves", "state", "sales",
    "liquidity", "pump", "orders", "controller", "season_policy", "entrypoint",
)
MARKER = "# KAGGLE_BODY_START\n"


def _strip_loader(source: str) -> str:
    pattern = r"(?ms)^[ \t]*# DEV_PAYLOAD_LOADER_BEGIN\n.*?^[ \t]*# DEV_PAYLOAD_LOADER_END\n\n?"
    source, count = re.subn(pattern, "", source, count=1)
    if count != 1:
        raise RuntimeError("legacy payload loader markers missing")
    return source


def _replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise RuntimeError(f"expected exactly one occurrence: {old[:70]}")
    return source.replace(old, new, 1)


def build_main() -> Path:
    legacy = (PKG / "legacy" / "sub39_runtime.py").read_text(encoding="utf-8")
    legacy = _strip_loader(legacy)
    legacy = _replace_once(
        legacy,
        "# Ahmed Berat Ozer: V39 prefix/terminal, shared-action encoding and controllers.\n\n_R108_DATA",
        "# Ahmed Berat Ozer: V39 prefix/terminal, shared-action encoding and controllers.\n_R108_DATA",
    )
    payloads = PKG / "payloads"
    legacy = _replace_once(
        legacy,
        '_R108_DATA=json.loads(zlib.decompress(base64.b85decode(_load_payload("r108.b85"))))',
        "_R108_DATA=json.loads(zlib.decompress(base64.b85decode(" + repr((payloads / "r108.b85").read_text(encoding="ascii")) + ")))",
    )
    legacy = _replace_once(
        legacy,
        '_V92_P_BLOB = _load_payload("v92_p.b85")',
        "_V92_P_BLOB = " + repr((payloads / "v92_p.b85").read_text(encoding="ascii")),
    )

    sections = []
    for name in MODULES:
        source = (PKG / "layers" / f"{name}.py").read_text(encoding="utf-8")
        if source.count(MARKER) != 1:
            raise RuntimeError(f"bundle marker missing or duplicated in {name}.py")
        sections.append(source.split(MARKER, 1)[1])
    bundle = legacy + "".join(sections)
    ast.parse(bundle, filename="main.py")
    DIST.mkdir(parents=True, exist_ok=True)
    main = DIST / "main.py"
    main.write_bytes(bundle.replace("\n", "\r\n").encode("utf-8"))
    return main


def pack() -> Path:
    main = build_main()
    data = main.read_bytes()
    archive = DIST / "submission.tar.gz"
    with archive.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as tar:
                info = tarfile.TarInfo("main.py")
                info.size = len(data)
                info.mode = 0o644
                info.mtime = 0
                tar.addfile(info, io.BytesIO(data))
    return archive


if __name__ == "__main__":
    archive = pack()
    main = DIST / "main.py"
    print(f"main: {main}")
    print(f"sha256: {hashlib.sha256(main.read_bytes()).hexdigest()}")
    print(f"archive: {archive}")
