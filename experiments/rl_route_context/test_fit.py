import pytest

from fit import _require_matching_base, _router_suffix, fit


def _row(shops, seed, opponent, delta=30, *, seat=None, errors=(0, 0)):
    row = {
        "source": 105,
        "target": 107,
        "shops": list(shops),
        "seed": seed,
        "opponent": opponent,
        "delta": delta,
        "mpc_errors": list(errors),
    }
    if seat is not None:
        row["seat"] = seat
    return row


def test_order_and_adverse_cell_change_decision():
    rows = []
    for shops, bad in ((("BAKERY", "ICE_CREAM_SHOP"), False),
                       (("ICE_CREAM_SHOP", "BAKERY"), True)):
        for seed in (1, 2, 3):
            for opponent in ("v54", "v50", "sub39"):
                delta = -1 if bad and seed == 3 and opponent == "sub39" else 30
                rows.append(_row(shops, seed, opponent, delta))
    policy, report = fit(rows, min_seeds=3)
    assert policy == {("BAKERY", "ICE_CREAM_SHOP"): 107}
    assert [r["eligible"] for r in report] == [True, False]


def test_incomplete_paired_design_is_not_promoted():
    rows = []
    shops = ("BAKERY", "ICE_CREAM_SHOP")
    for seed in (1, 2, 3):
        for opponent in ("v54", "v50", "sub39"):
            if seed == 3 and opponent == "sub39":
                continue
            rows.append(_row(shops, seed, opponent))
    policy, report = fit(rows, min_seeds=3)
    assert policy == {}
    assert report[0]["complete_design"] is False
    assert report[0]["eligible"] is False


def test_malformed_rows_raise_instead_of_asserting():
    row = _row(("BAKERY", "ICE_CREAM_SHOP"), 1, "v54", errors=(1, 0))
    with pytest.raises(ValueError, match="MPC errors"):
        fit([row], min_seeds=1, min_opponents=1)


def test_duplicate_cell_rejected():
    row = _row(("BAKERY", "ICE_CREAM_SHOP"), 1, "v54")
    with pytest.raises(ValueError, match="duplicate experimental cell"):
        fit([row, dict(row)], min_seeds=1, min_opponents=1)


def test_training_base_must_match():
    rows = [{"base_sha256": "old"}, {"base_sha256": "new"}]
    with pytest.raises(ValueError, match="current base"):
        _require_matching_base(rows, "new")


def test_generated_router_uses_safe_field_access():
    suffix = _router_suffix({("BAKERY", "ICE_CREAM_SHOP"): 107})
    assert "observation['town']" not in suffix
    assert "_get(observation, 'town', {})" in suffix
