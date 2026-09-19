"""Build reproducible Submission 31 merging the 2,945.7 v9/4 chassis with our methods."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def extract_notebook_main():
    nb_path = ROOT / 'other_people' / 'the-2945-farm-96-vs-the-top-10-public-bots.ipynb'
    with open(nb_path, 'r', encoding='utf-8') as f:
        nb = json.load(f)
    src = ''.join(nb['cells'][5]['source'])
    if src.startswith('%%writefile main.py\n'):
        src = src[len('%%writefile main.py\n'):]
    return src


def build(name='submission_31'):
    base_src = extract_notebook_main()
    layer_src = (HERE / 'sub31_layer.py').read_text(encoding='utf-8')
    
    source = base_src + '\n\n' + layer_src
    compile(source, name, 'exec')
    
    dest = ROOT / 'submissions' / name
    dest.mkdir(exist_ok=True, parents=True)
    
    main_file = dest / 'main.py'
    main_file.write_text(source, encoding='utf-8')
    
    tar_path = dest / 'submission.tar.gz'
    with tar_path.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as archive:
            info = archive.gettarinfo(str(main_file), arcname='main.py')
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            with main_file.open('rb') as content:
                archive.addfile(info, content)
                
    manifest = {
        'name': name,
        'base': 'the-2945-farm-96-vs-the-top-10-public-bots.ipynb (cell 5)',
        'layer': 'league_harness/sub31/sub31_layer.py',
        'sha256': {
            'main.py': hashlib.sha256(main_file.read_bytes()).hexdigest(),
            'submission.tar.gz': hashlib.sha256(tar_path.read_bytes()).hexdigest()
        }
    }
    (dest / 'build_manifest.json').write_text(json.dumps(manifest, indent=2))
    print(f"Submission 31 successfully built at: {dest}")
    print(f"  main.py sha256: {manifest['sha256']['main.py']}")
    print(f"  tar.gz  sha256: {manifest['sha256']['submission.tar.gz']}")
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--name', default='submission_31')
    args = parser.parse_args()
    build(args.name)

