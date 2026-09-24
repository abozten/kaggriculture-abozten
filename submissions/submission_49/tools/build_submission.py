#!/usr/bin/env python3
"""Build script for Submission 49: The Industrial Expansion Engine."""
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
CURRENT = PKG / "layers" / "sub49.py"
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
    current = CURRENT.read_text(encoding="utf-8")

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

    # Strip sub40 dev bridge
    marker40 = "_SUB39_PARENT = agent"
    idx40 = sub40.find(marker40)
    if idx40 < 0:
        raise RuntimeError("Sub40C body marker missing")
    sub40_body = sub40[idx40:]

    # Strip sub49 dev bridge
    marker49 = "_SUB40C_PARENT = agent"
    idx49 = current.find(marker49)
    if idx49 < 0:
        raise RuntimeError("Sub49 body marker missing")
    current_body = current[idx49:]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    bundle = legacy + "\n\n# --- SUB40C MPC LAYER ---\n" + sub40_body + "\n\n# --- SUB49 INDUSTRIAL LAYER ---\n" + current_body
    OUT.write_bytes(bundle.replace("\n", "\r\n").encode("utf-8"))

    # AST validation
    ast.parse(bundle)

    # Check last callable
    ns = {}
    exec(bundle, ns)
    callables = [k for k, v in ns.items() if callable(v)]
    if not callables or callables[-1] != "agent":
        raise RuntimeError(f"Last callable must be 'agent', got '{callables[-1] if callables else 'None'}'")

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

