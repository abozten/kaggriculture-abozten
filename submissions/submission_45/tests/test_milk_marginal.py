import copy
from pathlib import Path
import pytest
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kaggriculture.layers import sub40c, sub45


def _dummy_observation(step=25, milk_in_shed=20, milk_inv=10007, seat=0):
    prices = {
        'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
        'EGG': 50, 'MILK': sub40c._exact_market_price('MILK', milk_inv), 'WOOL': 200,
        'WHEAT': 25, 'FERTILIZER': 100
    }
    market_inv = {
        'CARROT': 10000, 'TOMATO': 10000, 'STRAWBERRY': 10000, 'MELON': 10000,
        'EGG': 10000, 'MILK': milk_inv, 'WOOL': 10000, 'WHEAT': 10000, 'FERTILIZER': 10000
    }
    farm0 = {
        'money': 3000,
        'tiles': [[None] * 10 for _ in range(10)],
        'farmer': [4, 4],
        'hands': [],
        'unlocked_quadrants': ['NW'],
        'hires_today': 0,
    }
    farm1 = copy.deepcopy(farm0)
    return {
        'player': seat,
        'step': step,
        'day': step // 24,
        'hour': step % 24,
        'farms': [farm0, farm1],
        'private': {
            'shed': {'MILK': milk_in_shed},
            'seeds': {},
            'inventories': [{}],
        },
        'market': {
            'inventory': market_inv,
            'prices': prices,
        },
        'town': {'unlocked_shops': []},
    }


def test_milk_tail_price_sequential_constraint():
    """Assert Sub45 sells only the prefix of milk units whose marginal price >= 100."""
    # At inventory 10026, the first three units clear the 100-coin hurdle.
    # The fourth unit (inventory 10029) quotes 99 and must remain in storage.
    obs = _dummy_observation(step=25, milk_in_shed=20, milk_inv=10026)
    sub45._SUB45_OPENING[0] = {'start': 3000, 'net_spend': 0}

    # Reset telemetry
    sub45._SUB45_REPORT['milk_early_units'] = 0
    sub45._SUB45_REPORT['milk_early_rejected_units'] = 0

    action = sub45.agent(obs)
    market = action.get('market', [])
    milk_sells = [o for o in market if len(o) >= 3 and o[0] == 'SELL' and o[1] == 'MILK']
    assert len(milk_sells) == 1, f"Expected 1 milk sell order, got {milk_sells}"
    assert milk_sells[0][2] == 3, f"Expected exactly 3 units sold, got {milk_sells[0][2]}"
    assert sub45._SUB45_REPORT['milk_early_units'] == 3
    assert sub45._SUB45_REPORT['milk_early_rejected_units'] == 17


def test_mandatory_sale_bypass_not_suppressed():
    """Construct parent mandatory milk liquidation below 100; assert Sub45 preserves it."""
    obs = _dummy_observation(step=25, milk_in_shed=20, milk_inv=10050) # price well below 100
    sub45._SUB45_OPENING[0] = {'start': 3000, 'net_spend': 0}

    # Mock parent returning a mandatory/chassis sale
    orig_parent = sub45._SUB40C_PARENT
    try:
        def mock_parent(o, c=None):
            return {
                'farmer': ['PASS'],
                'hands': [],
                'market': [['SELL', 'MILK', 15]]  # mandatory parent order
            }
        sub45._SUB40C_PARENT = mock_parent
        action = sub45.agent(obs)
        market = action.get('market', [])
        assert ['SELL', 'MILK', 15] in market, "Mandatory milk sale was suppressed or truncated!"
    finally:
        sub45._SUB40C_PARENT = orig_parent

