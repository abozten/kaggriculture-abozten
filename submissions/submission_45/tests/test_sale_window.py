import pytest
from test_milk_marginal import _dummy_observation
from kaggriculture.layers import sub45


@pytest.mark.parametrize("step", [0, 24, 26, 700, 701, 718])
def test_optional_sale_window(monkeypatch, step):
    obs = _dummy_observation(step=step, milk_inv=10026)
    monkeypatch.setattr(sub45, "_SUB40C_PARENT", lambda *args: {"market": []})
    assert sub45.agent(obs)["market"] == []


def test_below_hurdle_milk_is_held(monkeypatch):
    obs = _dummy_observation(milk_inv=10030)
    monkeypatch.setattr(sub45, "_SUB40C_PARENT", lambda *args: {"farmer": ["WEST"], "hands": [["PASS"]], "market": []})
    action = sub45.agent(obs)
    assert action == {"farmer": ["WEST"], "hands": [["PASS"]], "market": []}


def test_market_slots_are_preserved(monkeypatch):
    obs = _dummy_observation(milk_inv=10026)
    orders = [["HIRE"]] * 10
    monkeypatch.setattr(sub45, "_SUB40C_PARENT", lambda *args: {"market": orders[:]})
    assert sub45.agent(obs)["market"] == orders


def test_opening_specific_floor_is_still_respected(monkeypatch):
    # 133-coin opening keeps the 80% milk floor (128), above the new minimum.
    obs = _dummy_observation(milk_inv=10013)
    sub45._SUB45_OPENING[0] = {"net_spend": 133}
    monkeypatch.setattr(sub45, "_SUB40C_PARENT", lambda *args: {"market": []})
    assert sub45.agent(obs)["market"] == [["SELL", "MILK", 3]]
