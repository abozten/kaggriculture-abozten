#!/usr/bin/env python3
"""Make a diagnostic race48 variant with the original horizon on three loss openings."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
BASE = ROOT / 'submissions' / 'submission_66' / 'build' / 'race48' / 'main.py'
OUT = ROOT / 'submissions' / 'submission_66' / 'build' / 'race48_guarded' / 'main.py'

def main():
    src = BASE.read_text(encoding='utf-8-sig')
    old = "V9_RACE_ITEMS = ('MILK', 'WOOL') if '|'.join(shops[:2]) == 'BRUNCH_SPOT|SMOOTHIE_SHOP' else (\"CARROT\", \"TOMATO\", \"STRAWBERRY\", \"MELON\", \"EGG\", \"MILK\", \"WOOL\")"
    new = """pair = '|'.join(shops[:2])
    if pair == 'BRUNCH_SPOT|SMOOTHIE_SHOP':
        V9_RACE_ITEMS = ('MILK', 'WOOL')
    elif pair in ('ICE_CREAM_SHOP|SMOOTHIE_SHOP', 'ICE_CREAM_SHOP|ICE_CREAM_SHOP', 'SMOOTHIE_SHOP|PIZZA_SHOP', 'ICE_CREAM_SHOP|YARN_STORE'):
        V9_RACE_ITEMS = ()
    else:
        V9_RACE_ITEMS = (\"CARROT\", \"TOMATO\", \"STRAWBERRY\", \"MELON\", \"EGG\", \"MILK\", \"WOOL\")"""
    if src.count(old) != 1:
        raise RuntimeError('race item selector not found uniquely')
    src = src.replace(old, new, 1)
    # race48 only changes the default from 44 to 48; keep the incumbent horizon.
    src = src.replace('V9_RACE_DEFAULT = V9_RACE_MAX = 48', 'V9_RACE_DEFAULT = 44\nV9_RACE_MAX = 48')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(src, encoding='utf-8')
    print(OUT)

if __name__ == '__main__':
    main()
