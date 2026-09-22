"""Economic decisions must use the official market's actual unit quotes."""
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kaggriculture.layers.economics import _exact_buy_cost, _exact_buy_fill, _exact_sell_revenue
from kaggriculture.layers.orders import _exact_order_cost, _sub40c_compile_orders
from kaggriculture.layers.pump import _simulate_lockstep_round_trip
from kaggriculture.layers.state import _mpc_state


def test_uncontested_buy_sell_round_trip_breaks_even():
    for item in ("WHEAT", "FERTILIZER"):
        for inv in (9900, 10000, 10100):
            cost, after_buy = _exact_buy_cost(item, inv, 7)
            revenue, after_sell = _exact_sell_revenue(item, after_buy, 7)
            assert revenue == cost
            assert after_sell == inv


def test_order_cost_quotes_post_buy_inventory():
    for item in ("WHEAT", "FERTILIZER"):
        expected, _ = _exact_buy_cost(item, 10000, 10)
        assert _exact_order_cost(["BUY_PRODUCT", item, 10], 10000,
                                 ["NW"], 0, {item: 10000}, {}) == expected
    assert _exact_buy_cost("WHEAT", 1, 3)[1] == -2


def test_two_buyers_get_same_price_per_unit():
    # At each round both players receive one quote before inventory changes.
    # With two buyers of one unit each, each pays the same post-buy quote.
    from kaggriculture.layers.economics import _exact_market_price
    quoted = _exact_market_price("WHEAT", 9999)
    assert _simulate_lockstep_round_trip(10000, 1, 1, 0, 0, 0, None) == -quoted + _exact_market_price("WHEAT", 9998)
    assert _simulate_lockstep_round_trip(10000, 1, 1, 0, 0, 1, None) == -quoted + _exact_market_price("WHEAT", 9998)


def test_partial_purchase_stops_at_cash_or_shed_capacity():
    first, _ = _exact_buy_cost("WHEAT", 10000, 1)
    spent, inventory, filled = _exact_buy_fill("WHEAT", 10000, 10, first, 100)
    assert (spent, inventory, filled) == (first, 9999, 1)
    spent, inventory, filled = _exact_buy_fill("WHEAT", 10000, 10, 10000, 2)
    assert (spent, inventory, filled) == (*_exact_buy_cost("WHEAT", 10000, 2), 2)


@pytest.mark.parametrize("step", [50, 710])
def test_must_sell_never_funds_more_than_physical_stock(step):
    st = _mpc_state({"player": 0, "step": step})
    st["pending_unwind"] = 0
    orders = _sub40c_compile_orders(
        raw_market=[["SELL", "CARROT", 999], ["BUY_SEED", "MELON", 20]],
        projected_stock={"CARROT": 3}, step=step, prices={"CARROT": 35},
        market_inv={"CARROT": 10000}, cash=0, required_cash=0, town_shops=[],
        farm_tiles=[], unlocked_quads=["NW"], hires_today=0, st=st,
    )
    assert ["SELL", "CARROT", 3] in orders
    assert not any(o[0] == "BUY_SEED" for o in orders)
