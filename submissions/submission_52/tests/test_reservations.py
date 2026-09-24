"""Delayed commitments survive; crop dates are respected and animal housing can be prepared early."""
import copy
import importlib.util
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location("farm52_reservation_tests", SRC / "farm.py")
farm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(farm)


def state(empty=()):
    tiles = [["LOCKED"] * 10 for _ in range(10)]
    for x, y in empty:
        tiles[y][x] = None
    return {"tiles": tiles, "unlocked_quadrants": ["NW"]}


def controller(events):
    return farm.Farm({"events": events, "filler": {"carrot_frac": 0, "last_day": -1}})


def plant(crop, day):
    return dict(kind="PLANT", crop=crop, planted_day=day, watered_today=True,
                consecutive_unwatered=0, yield_units=0, fertilized_until_day=-1)


def test_delayed_land_does_not_discard_crop_event():
    f = controller([dict(day=6, type="crop", crop="STRAWBERRY", n=2)])
    board = state()
    f.reserve({"day": 6}, board)
    assert not f.reserved
    board["unlocked_quadrants"].append("NE")
    board["tiles"][0][5] = board["tiles"][0][6] = None
    f.reserve({"day": 8}, board)
    assert set(f.reserved) == {(5, 0), (6, 0)}


def test_partial_event_retries_only_unassigned_tiles_after_completion():
    events = [dict(day=4, type="crop", crop="STRAWBERRY", n=3)]
    before = copy.deepcopy(events)
    f = controller(events)
    board = state([(0, 0)])
    f.reserve({"day": 4}, board)
    assert len(f.reserved) == 1
    board["tiles"][0][0] = plant("STRAWBERRY", 4)
    board["tiles"][0][1] = None
    f.reserve({"day": 5}, board)
    assert set(f.reserved) == {(1, 0)}
    board["tiles"][0][1] = plant("STRAWBERRY", 5)
    board["tiles"][0][2] = None
    f.reserve({"day": 6}, board)
    assert set(f.reserved) == {(2, 0)}
    board["tiles"][0][2] = plant("STRAWBERRY", 6)
    board["tiles"][0][3] = None
    f.reserve({"day": 7}, board)
    assert not f.reserved
    assert events == before


def test_overdue_event_can_reserve_filler_maturing_today():
    f = controller([dict(day=4, type="crop", crop="STRAWBERRY", n=1)])
    board = state()
    board["tiles"][0][0] = plant("WHEAT", 3)
    f.reserve({"day": 5}, board)
    assert not f.reserved
    f.reserve({"day": 6}, board)
    assert (0, 0) in f.reserved


def test_completed_animal_reservation_is_not_repeated():
    f = controller([dict(day=0, type="animal", kind="GOOSE", n=1)])
    board = state([(4, 4), (3, 4)])
    f.reserve({"day": 0}, board)
    assert set(f.reserved) == {(4, 4)}
    board["tiles"][4][4] = {"kind": "COOP", "animal": "GOOSE", "placed_day": 0}
    f.reserve({"day": 1}, board)
    assert not f.reserved


def test_pending_reservations_are_not_counted_twice():
    f = controller([dict(day=0, type="crop", crop="MELON", n=2)])
    board = state([(0, 0), (1, 0), (2, 0)])
    f.reserve({"day": 0}, board)
    first = dict(f.reserved)
    f.reserve({"day": 0}, board)
    f.reserve({"day": 1}, board)
    assert f.reserved == first
    assert len(first) == 2


def test_repeated_crop_uses_own_reservation_date():
    f = controller([dict(day=0, type="crop", n=1, crop="STRAWBERRY"),
                    dict(day=4, type="crop", n=1, crop="STRAWBERRY")])
    board = state([(0, 0)])
    f.reserved[(0, 0)] = ("crop", "STRAWBERRY", 4)
    private = {"shed": {}, "inventories": [{}]}
    assert (0, 0) not in f.jobs({"day": 3, "hour": 0}, board, private)
    assert f.jobs({"day": 4, "hour": 0}, board, private)[(0, 0)] == ["PLANT:STRAWBERRY", "WATER"]


@pytest.mark.parametrize("tile,expected", [
    (None, ["BUILD_COOP", "PLACE:GOOSE"]),
    ({"kind": "COOP"}, ["PLACE:GOOSE"]),
])
def test_later_animal_batches_keep_early_housing_preparation(tile, expected):
    f = controller([dict(day=0, type="animal", kind="GOOSE", n=2),
                    dict(day=4, type="animal", kind="GOOSE", n=2)])
    board = state([(0, 0)])
    board["tiles"][0][0] = tile
    f.reserved[(0, 0)] = ("animal", "GOOSE", 4)
    private = {"shed": {}, "inventories": [{}]}
    assert f.jobs({"day": 3, "hour": 0}, board, private)[(0, 0)] == expected


def test_early_housing_does_not_purchase_future_animals():
    f = controller([dict(day=0, type="animal", kind="GOOSE", n=2),
                    dict(day=4, type="animal", kind="GOOSE", n=2)])
    board = state([(0, 0)])
    f.reserved[(0, 0)] = ("animal", "GOOSE", 4)
    private = {"shed": {}, "inventories": [{}], "seeds": {}}
    obs = {"day": 3, "hour": 4, "market": {"prices": {"WHEAT": 30, "FERTILIZER": 60}}}
    jobs = f.jobs(obs, board, private)
    assert not any(o[0] == "BUY_ANIMAL" for o in f.morning_buys(obs, board, private, jobs, 10000))


def test_oldest_pending_event_gets_new_space_first():
    f = controller([dict(day=6, type="crop", crop="TOMATO", n=1),
                    dict(day=4, type="crop", crop="STRAWBERRY", n=1)])
    board = state([(0, 0)])
    f.reserve({"day": 7}, board)
    assert f.reserved[(0, 0)] == ("crop", "STRAWBERRY", 4)


def test_reservations_do_not_include_locked_or_distant_future_tiles():
    f = controller([dict(day=7, type="crop", crop="MELON", n=1)])
    board = state([(0, 0)])
    f.reserve({"day": 3}, board)
    assert not f.reserved
    f.reserve({"day": 4}, board)
    assert set(f.reserved) == {(0, 0)}
