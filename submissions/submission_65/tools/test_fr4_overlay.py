#!/usr/bin/env python3
"""Build Sub65 plus Sub63's fr4 layer and verify it on the exact Ghost tape."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
S62 = ROOT / 'submissions' / 'submission_62' / 'dist' / 'main.py'
S65 = ROOT / 'submissions' / 'submission_65' / 'dist' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_65' / 'build' / 'sub65_fr4' / 'main.py'
REPLAY = ROOT / 'submissions' / 'submission_62' / 'runs' / 'official62' / 'losses' / 'episode-113851390-replay.json'
RESULT = ROOT / 'submissions' / 'submission_65' / 'runs' / 'ghost_fr4.jsonl'


def main():
    sys.path.insert(0, str(ROOT / 'submissions' / 'submission_63' / 'tools'))
    import eg_build

    base62 = S62.read_text(encoding='utf-8-sig')
    sub63_fr4 = eg_build.src_for('fr4')
    if not sub63_fr4.startswith(base62):
        raise RuntimeError('Sub63 fr4 builder no longer matches the frozen Sub62 source')
    layer = sub63_fr4[len(base62):]
    candidate = S65.read_text(encoding='utf-8-sig') + '\n' + layer
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(candidate, encoding='utf-8')

    payload = json.loads(REPLAY.read_text(encoding='utf-8'))
    seat = payload['info']['TeamNames'].index('abozten')
    sys.path.insert(0, str(ROOT / 'submissions' / 'submission_60' / 'tools'))
    import pinned
    row = pinned.run(str(REPLAY), seat, str(OUT))
    row.update({'candidate': 'sub65_plus_sub63_fr4', 'baseline_ghost_margin': 93})
    RESULT.write_text(json.dumps(row) + '\n', encoding='utf-8')
    print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
