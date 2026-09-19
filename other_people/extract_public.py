import json
import pathlib

def extract(nb_path, out_dir):
    with open(nb_path, 'r', encoding='utf-8') as f:
        nb = json.load(f)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for i, cell in enumerate(nb['cells']):
        src = ''.join(cell.get('source', []))
        if 'SOURCE_BYTES' in src and 'write_bytes' in src:
            scope = {'WORKDIR': out, 'Path': pathlib.Path}
            exec(src, scope)
            target = out / 'main.py'
            print(f'Extracted {nb_path} -> {target} (size: {target.stat().st_size})')
            return
    print(f'Warning: no SOURCE_BYTES found in {nb_path}')

if __name__ == '__main__':
    extract('other_people/kaggriculture-v50-early-yarn-commit.ipynb', 'other_people/v50')
    extract('other_people/kaggriculture-v47-reactive-market-coordination.ipynb', 'other_people/v47')
    extract('other_people/farming-score-v2-a-better-approach.ipynb', 'other_people/farming_score_v2')

