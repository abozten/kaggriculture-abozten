from fit import fit


def test_order_and_adverse_cell_change_decision():
    rows = []
    for shops, bad in ((["BAKERY", "ICE_CREAM_SHOP"], False),
                       (["ICE_CREAM_SHOP", "BAKERY"], True)):
        for seed in (1, 2, 3):
            for opponent in ("v54", "v50", "sub39"):
                delta = -1 if bad and seed == 3 and opponent == "sub39" else 30
                rows.append({"source": 105, "target": 107, "shops": shops,
                             "seed": seed, "opponent": opponent, "delta": delta,
                             "mpc_errors": [0, 0]})
    policy, report = fit(rows, min_seeds=3)
    assert policy == {("BAKERY", "ICE_CREAM_SHOP"): 107}
    assert [r["eligible"] for r in report] == [True, False]
