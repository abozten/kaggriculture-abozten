#!/usr/bin/env python3
"""Build the state-gated Sub66 with the Sub63 hz72 setting across all openings."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
BASE = ROOT / 'submissions' / 'submission_66' / 'build' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'race72' / 'main.py'
ALL_ITEMS = '("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL")'


def main():
    src = BASE.read_text(encoding='utf-8-sig')
    if src.count('V9_RACE_ITEMS = ()') != 1:
        raise RuntimeError('expected exactly one Sub64 hzoff assignment')
    src = src.replace('V9_RACE_ITEMS = ()', 'V9_RACE_ITEMS = ' + ALL_ITEMS, 1)
    old = "V9_RACE_ITEMS = ('MILK', 'WOOL') if '|'.join(shops[:2]) == 'BRUNCH_SPOT|SMOOTHIE_SHOP' else ()"
    new = "V9_RACE_ITEMS = ('MILK', 'WOOL') if '|'.join(shops[:2]) == 'BRUNCH_SPOT|SMOOTHIE_SHOP' else " + ALL_ITEMS
    if src.count(old) != 1:
        raise RuntimeError('target-pair RACE item assignment not found')
    src = src.replace(old, new, 1)
    src += '\nV9_RACE_DEFAULT = V9_RACE_MAX = 72\n'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(src, encoding='utf-8')
    print(OUT)


if __name__ == '__main__':
    main()
