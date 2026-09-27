#!/usr/bin/env python3
"""Build the state-gated Ghost candidate plus the validated Sub63 fr4 layer."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
S62 = ROOT / 'submissions' / 'submission_62' / 'dist' / 'main.py'
S65 = ROOT / 'submissions' / 'submission_65' / 'dist' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'fr4' / 'main.py'


def main():
    sys.path.insert(0, str(ROOT / 'submissions' / 'submission_63' / 'tools'))
    import eg_build

    base62 = S62.read_text(encoding='utf-8-sig')
    built63 = eg_build.src_for('fr4')
    if not built63.startswith(base62):
        raise RuntimeError('Sub63 fr4 builder no longer matches frozen Sub62 source')
    fr4 = built63[len(base62):]
    state_gate = (ROOT / 'submissions' / 'submission_66' / 'build' / 'main.py').read_text(encoding='utf-8-sig')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(state_gate + '\n' + fr4, encoding='utf-8')
    print(OUT)


if __name__ == '__main__':
    main()
