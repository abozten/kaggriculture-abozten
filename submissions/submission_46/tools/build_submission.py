#!/usr/bin/env python3
from pathlib import Path
import ast
import hashlib
import re
import gzip
import io
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "kaggriculture"
LEGACY = PKG / "legacy" / "sub39_runtime.py"
SUB40 = PKG / "layers" / "sub40c.py"
CURRENT = PKG / "layers" / "sub46.py"
PAYLOADS = PKG / "payloads"
OUT = ROOT / "dist" / "main.py"


def _strip_between(text: str, begin: str, end: str) -> str:
    pattern = re.compile(rf"(?ms)^[ \t]*# {re.escape(begin)}\n.*?^[ \t]*# {re.escape(end)}\n\n?")
    out, n = pattern.subn("", text, count=1)
    if n != 1:
        raise RuntimeError(f"marker block not found: {begin}..{end}")
    return out


def build() -> Path:
    legacy = LEGACY.read_text(encoding="utf-8")
    sub40 = SUB40.read_text(encoding="utf-8")
    r108 = (PAYLOADS / "r108.b85").read_text(encoding="ascii")
    v92 = (PAYLOADS / "v92_p.b85").read_text(encoding="ascii")

    legacy = _strip_between(legacy, "DEV_PAYLOAD_LOADER_BEGIN", "DEV_PAYLOAD_LOADER_END")
    legacy = legacy.replace(
        "# Ahmed Berat Ozer: V39 prefix/terminal, shared-action encoding and controllers.\n\n_R108_DATA",
        "# Ahmed Berat Ozer: V39 prefix/terminal, shared-action encoding and controllers.\n_R108_DATA",
        1,
    )
    legacy = legacy.replace(
        '_R108_DATA=json.loads(zlib.decompress(base64.b85decode(_load_payload("r108.b85"))))',
        "_R108_DATA=json.loads(zlib.decompress(base64.b85decode(" + repr(r108) + ")))",
        1,
    )
    legacy = legacy.replace(
        '_V92_P_BLOB = _load_payload("v92_p.b85")',
        "_V92_P_BLOB = " + repr(v92),
        1,
    )

    marker = "_SUB39_PARENT = agent"
    idx = sub40.find(marker)
    if idx < 0:
        raise RuntimeError("Sub40C body marker missing")
    sub40_body = sub40[idx:]

    current = CURRENT.read_text(encoding="utf-8")
    current_marker = "_SUB40C_PARENT = agent"
    current_index = current.find(current_marker)
    if current_index < 0:
        raise RuntimeError("Sub46 body marker missing")
    current_body = current[current_index:]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    bundle = legacy + sub40_body + current_body
    OUT.write_bytes(bundle.replace("\n", "\r\n").encode("utf-8"))
    ast.parse(bundle)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        data = OUT.read_bytes()
        member = tarfile.TarInfo("main.py")
        member.size = len(data)
        member.mode = 0o644
        archive.addfile(member, io.BytesIO(data))
    (OUT.parent / "submission.tar.gz").write_bytes(gzip.compress(raw.getvalue(), mtime=0))
    return OUT


if __name__ == "__main__":
    p = build()
    data = p.read_bytes()
    print(p)
    print("sha256", hashlib.sha256(data).hexdigest())
    print("bytes", len(data))

