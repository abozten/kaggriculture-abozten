"""Shim forwarding to league_harness/sub27/build_recovery.py."""
import runpy
from pathlib import Path

if __name__ == '__main__':
    target = Path(__file__).parent / 'sub27' / 'build_recovery.py'
    runpy.run_path(str(target), run_name='__main__')
