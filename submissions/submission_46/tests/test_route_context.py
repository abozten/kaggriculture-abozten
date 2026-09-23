import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kaggriculture.layers import sub46


def test_route_context_switches_when_matched(monkeypatch):
    monkeypatch.setattr(sub46, "_RL_CONTEXT_PARENT_ROUTER", lambda obs, s, st: 105)
    policy = sub46._RL_CONTEXT_POLICY
    for shops, target in policy.items():
        state = {"route": 105}
        obs = {"town": {"unlocked_shops": list(shops)}}
        route = sub46._rl_context_router(obs, 144, state)
        assert route == target
        assert state["route"] == target


def test_route_context_ignores_non_matching_shops(monkeypatch):
    monkeypatch.setattr(sub46, "_RL_CONTEXT_PARENT_ROUTER", lambda obs, s, st: 105)
    state = {"route": 105}
    obs = {"town": {"unlocked_shops": ["DAIRY_FARM", "PRODUCE_MARKET"]}}
    route = sub46._rl_context_router(obs, 144, state)
    assert route == 105
    assert state["route"] == 105


def test_route_context_only_triggers_at_step_144(monkeypatch):
    monkeypatch.setattr(sub46, "_RL_CONTEXT_PARENT_ROUTER", lambda obs, s, st: 105)
    policy = sub46._RL_CONTEXT_POLICY
    first_shops = list(list(policy.keys())[0])
    for step in (0, 72, 143, 145, 200):
        state = {"route": 105}
        obs = {"town": {"unlocked_shops": first_shops}}
        route = sub46._rl_context_router(obs, step, state)
        assert route == 105


def test_route_context_ignores_other_parent_routes(monkeypatch):
    # If parent router picked route 100 or 108, do not switch
    monkeypatch.setattr(sub46, "_RL_CONTEXT_PARENT_ROUTER", lambda obs, s, st: 100)
    policy = sub46._RL_CONTEXT_POLICY
    first_shops = list(list(policy.keys())[0])
    state = {"route": 100}
    obs = {"town": {"unlocked_shops": first_shops}}
    route = sub46._rl_context_router(obs, 144, state)
    assert route == 100
    assert state["route"] == 100


def test_route_context_safe_field_access(monkeypatch):
    monkeypatch.setattr(sub46, "_RL_CONTEXT_PARENT_ROUTER", lambda obs, s, st: 105)
    state = {"route": 105}
    # Completely empty obs
    route = sub46._rl_context_router({}, 144, state)
    assert route == 105

    # Town present but empty
    route = sub46._rl_context_router({"town": {}}, 144, state)
    assert route == 105

    # Town present with 1 shop only
    route = sub46._rl_context_router({"town": {"unlocked_shops": ["BAKERY"]}}, 144, state)
    assert route == 105

