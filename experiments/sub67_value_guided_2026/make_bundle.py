"""Create the Colab upload bundle with no simulation or model training."""
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
S67 = ROOT / "submissions" / "submission_67"
OUT = HERE / "sub67_value_guided_bundle.zip"


def main():
    files = [HERE / "train.py", S67 / "data2" / "index.jsonl",
             S67 / "models" / "v2.pt", S67 / "models" / "v2.json",
             S67 / "tools" / "train.py", S67 / "tools" / "build.py",
             S67 / "src" / "feat.py", S67 / "src" / "net.py",
             S67 / "src" / "agent.py", S67 / "build" / "v2f" / "main.py"]
    files.extend(sorted((S67 / "data2").glob("*_*.npz")))
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    manifest = {}
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            archive.write(path, rel)
            manifest[rel] = {"sha256": digest.hexdigest(), "bytes": path.stat().st_size}
        archive.writestr("bundle_manifest.json", json.dumps(manifest, sort_keys=True, indent=2))
    print(f"{OUT} ({OUT.stat().st_size / 1e6:.1f} MB; {len(files)} files)")


if __name__ == "__main__":
    main()
