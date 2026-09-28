"""Package CPU/GPU paired-evaluation code, frozen agents and completed candidates."""
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
S67 = ROOT / "submissions" / "submission_67"
RESULTS = HERE / "sub67_value_guided_results.zip"
OUT = HERE / "sub67_paired_eval_bundle.zip"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    if not RESULTS.is_file():
        raise FileNotFoundError(f"Colab training results missing: {RESULTS}")
    if not (S67 / "build/v2f/main.py").is_file():
        raise FileNotFoundError("frozen v2f build missing")
    files = [
        HERE / "paired_eval.py",
        ROOT / "fastsim.py",
        ROOT / "submissions/submission_53/tools/gauntlet.py",
        ROOT / "submissions/submission_53/tools/gauntlet_fast.py",
        S67 / "tools/bgauntlet.py", S67 / "tools/train.py", S67 / "src/feat.py",
        S67 / "data2/index.jsonl",
        S67 / "build/v2f/main.py", S67 / "build/v3f/main.py",
        ROOT / "submissions/submission_66/dist/main.py",
        ROOT / "submissions/submission_58/dist/main.py",
        ROOT / "other_people/pop_robust/main.py",
        ROOT / "other_people/cha22/main.py",
    ]
    candidate_paths = [f"submissions/submission_67/build/{name}/main.py"
                       for name in ("vg26_s00_e3", "vg26_s50_e3")]
    manifest = {}
    with zipfile.ZipFile(RESULTS) as source, zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_STORED) as dest:
        if source.testzip() is not None:
            raise RuntimeError("training result ZIP failed CRC check")
        for path in files:
            if not path.is_file():
                raise FileNotFoundError(path)
            rel = path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            dest.writestr(rel, data)
            manifest[rel] = {"bytes": len(data), "sha256": digest(data)}
        for rel in candidate_paths:
            data = source.read(rel)
            dest.writestr(rel, data)
            manifest[rel] = {"bytes": len(data), "sha256": digest(data)}
        dest.writestr("eval_bundle_manifest.json", json.dumps({
            "files": manifest, "source_results_sha256": digest(RESULTS.read_bytes()),
            "environment": "kaggle-environments==1.32.7",
            "status": "experimental; paired full-game screen only",
        }, indent=2))
    print(f"{OUT} ({OUT.stat().st_size / 1e6:.1f} MB; {len(manifest)} files)")


if __name__ == "__main__":
    main()
