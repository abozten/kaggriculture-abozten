"""Build isolated experimental order-bandit wrapper over the frozen v2f file."""
import base64
import sys
from pathlib import Path


def main():
    s67 = Path(__file__).resolve().parents[1]
    weights = Path(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else 'order_bandit'
    base = s67 / 'build' / 'v2f' / 'main.py'
    out = s67 / 'build' / name / 'main.py'
    if not base.is_file() or not weights.is_file():
        raise FileNotFoundError((base, weights))
    overlay = (s67 / 'tools' / 'order_overlay.py').read_text(encoding='utf-8')
    overlay = overlay.replace('ORDER_BANDIT_WEIGHTS', base64.b64encode(weights.read_bytes()).decode('ascii'))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(base.read_text(encoding='utf-8') + '\n' + overlay, encoding='utf-8')
    print('experimental, not promoted:', out)


if __name__ == '__main__':
    main()
