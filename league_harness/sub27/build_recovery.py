"""Build the loss-derived submission as a standalone Python agent and archive."""
from pathlib import Path
import shutil
import tarfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'submissions' / 'submission_26'
DEST = ROOT / 'submissions' / 'submission_27'
LAYER_FILE = Path(__file__).parent / 'recovery_layer.py'


def main():
    DEST.mkdir(exist_ok=True)
    layer = LAYER_FILE.read_text(encoding='utf-8')
    base = (SOURCE / 'main.py').read_text(encoding='utf-8')
    (DEST / 'main.py').write_text(base + '\n\n' + layer, encoding='utf-8')
    shutil.copy2(SOURCE / 'policy_cpp.txt', DEST / 'policy_cpp.txt')
    with tarfile.open(DEST / 'submission.tar.gz', 'w:gz') as archive:
        for name in ('main.py', 'policy_cpp.txt'):
            archive.add(DEST / name, arcname=name)
    print(f"Successfully built {DEST / 'submission.tar.gz'}")


if __name__ == '__main__':
    main()

