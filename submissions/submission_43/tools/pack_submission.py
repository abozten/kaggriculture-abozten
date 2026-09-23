#!/usr/bin/env python3
"""Build and package Submission 43 into a Kaggle-ready submission.tar.gz."""

import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
MAIN = DIST / "main.py"
ARCHIVE_DIST = DIST / "submission.tar.gz"
ARCHIVE_ROOT = ROOT / "submission.tar.gz"


def main():
    # 1. Ensure dist/main.py is built
    build_script = ROOT / "tools" / "build_submission.py"
    subprocess.run([sys.executable, str(build_script)], check=True)
    
    data = MAIN.read_bytes()
    main_sha256 = hashlib.sha256(data).hexdigest()
    
    # 2. Package deterministically into submission.tar.gz
    for out_path in [ARCHIVE_DIST, ARCHIVE_ROOT]:
        with out_path.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
                with tarfile.open(fileobj=zipped, mode="w") as tar:
                    info = tarfile.TarInfo("main.py")
                    info.size = len(data)
                    info.mode = 0o644
                    info.mtime = 0
                    tar.addfile(info, io.BytesIO(data))
        
        tar_sha256 = hashlib.sha256(out_path.read_bytes()).hexdigest()
        print(f"Created: {out_path}")
        print(f"  size: {out_path.stat().st_size} bytes")
        print(f"  sha256: {tar_sha256}")
        
    print(f"\nmain.py sha256: {main_sha256}")
    print(f"main.py size: {len(data)} bytes")


if __name__ == "__main__":
    main()

