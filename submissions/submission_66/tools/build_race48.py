#!/usr/bin/env python3
"""Build the state-gated candidate with Sub62's native horizon and full race items."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
BASE = ROOT / 'submissions' / 'submission_66' / 'build' / 'race72' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'race48' / 'main.py'


def main():
    src = BASE.read_text(encoding='utf-8-sig')
    old = 'V9_RACE_DEFAULT = V9_RACE_MAX = 72'
    if src.count(old) != 1:
        raise RuntimeError('hz72 override missing')
    src = src.replace(old, 'V9_RACE_DEFAULT = V9_RACE_MAX = 48', 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(src, encoding='utf-8')
    print(OUT)


if __name__ == '__main__':
    main()
