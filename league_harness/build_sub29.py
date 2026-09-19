"""Build submission 29 as a standalone Python agent and archive."""
from pathlib import Path
import shutil
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'submissions' / 'submission_27'
DEST = ROOT / 'submissions' / 'submission_29'


def main():
    DEST.mkdir(exist_ok=True)
    layer = (ROOT / 'league_harness' / 'sub29_layer.py').read_text(encoding='utf-8')
    base = (SOURCE / 'main.py').read_text(encoding='utf-8')
    full_code = base + '\n\n' + layer
    
    # Verify syntax
    compile(full_code, str(DEST / 'main.py'), 'exec')
    
    (DEST / 'main.py').write_text(full_code, encoding='utf-8')
    shutil.copy2(SOURCE / 'policy_cpp.txt', DEST / 'policy_cpp.txt')
    with tarfile.open(DEST / 'submission.tar.gz', 'w:gz') as archive:
        for name in ('main.py', 'policy_cpp.txt'):
            archive.add(DEST / name, arcname=name)
    print(f"Successfully built {DEST / 'submission.tar.gz'}")


if __name__ == '__main__':
    main()

