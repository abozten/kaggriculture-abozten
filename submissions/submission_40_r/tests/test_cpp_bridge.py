"""Validate the C++ game's observed state against the installed interpreter."""
import contextlib
import io
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(PROJECT))


@pytest.mark.parametrize("seed", [1000, 5000])
def test_candidate_actions_and_market_state_match_official_engine(seed):
    if not (ROOT / "tools/cpp_bridge.dll").exists():
        pytest.skip("build cpp_bridge.dll first")
    from cpp_bridge import CppGame
    from fastsim import agent_view, new_state
    from kaggle_environments.envs.kaggriculture import kaggriculture as K

    import importlib.util
    spec = importlib.util.spec_from_file_location("candidate_parity", ROOT / "dist/main.py")
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec.loader.exec_module(module)
    spec_official = importlib.util.spec_from_file_location("candidate_parity_official", ROOT / "dist/main.py")
    module_official = importlib.util.module_from_spec(spec_official)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        spec_official.loader.exec_module(module_official)
    state, env = new_state(seed)
    game = CppGame(seed)
    passive = {"farmer": ["PASS"], "hands": [], "market": []}
    for turn in range(719):
        official = agent_view(state, 0)
        cpp = game.observe(0)
        assert cpp["step"] == official["step"] == turn
        assert cpp["market"]["inventory"] == official["market"]["inventory"]
        assert cpp["farms"][0]["money"] == official["farms"][0]["money"]
        assert cpp["private"]["shed"] == official["private"]["shed"]
        assert cpp["private"]["seeds"] == official["private"]["seeds"]
        assert cpp["town"]["unlocked_shops"] == official["town"]["unlocked_shops"]
        action = module.candidate_agent(cpp)
        assert action == module_official.candidate_agent(official)
        state[0].action = action
        state[1].action = passive
        K.interpreter(state, env)
        state[0].observation.step = turn + 1
        state[1].observation.step = turn + 1
        game.step(action, passive)
    assert game.money(0) == state[0].observation.farms[0]["money"]
    game.close()


def test_frozen_baseline_actions_match_in_live_mirror():
    if not (ROOT / "tools/cpp_bridge.dll").exists():
        pytest.skip("build cpp_bridge.dll first")
    from cpp_bridge import CppGame
    from fastsim import agent_view, new_state
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    import importlib.util

    source = ROOT.parent / "submission_40/dist/main.py"
    agents = []
    for name in ("mirror_official", "mirror_cpp"):
        spec = importlib.util.spec_from_file_location(name, source)
        mod = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            spec.loader.exec_module(mod)
        agents.append(mod.agent)

    state, env = new_state(1000)
    game = CppGame(1000)
    for turn in range(719):
        official_actions = [agents[0](agent_view(state, seat)) for seat in (0, 1)]
        cpp_actions = [agents[1](game.observe(seat)) for seat in (0, 1)]
        assert cpp_actions == official_actions, f"action mismatch at {turn}"
        for seat in (0, 1):
            state[seat].action = official_actions[seat]
        K.interpreter(state, env)
        for seat in (0, 1):
            state[seat].observation.step = turn + 1
        game.step(*cpp_actions)
        assert game.money(0) == state[0].observation.farms[0]["money"]
        assert game.money(1) == state[0].observation.farms[1]["money"]
        assert game.observe(0)["market"]["inventory"] == state[0].observation.market["inventory"]
    game.close()


@pytest.mark.parametrize("case", [
    "simultaneous_buy", "partial_fill", "full_shed", "price_floor",
    "duplicate_shops", "hire_reset", "competing_seeds", "maintenance", "terminal_sale",
])
def test_cpp_edge_case_matches_official_interpreter(case):
    if not (ROOT / "tools/cpp_bridge.dll").exists():
        pytest.skip("build cpp_bridge.dll first")
    from cpp_bridge import CppGame
    from fastsim import new_state
    from kaggle_environments.envs.kaggriculture import kaggriculture as K

    state, env = new_state(2121)
    game = CppGame(2121)
    actions = [{"farmer": ["PASS"], "hands": [], "market": []} for _ in range(2)]
    obs = state[0].observation

    def set_step(step):
        for player in state:
            player.observation.step = step
        game.set_step(step)

    def set_market(item, qty):
        obs.market["inventory"][item] = qty
        obs.market["prices"][item] = K.market_price(item, qty)
        game.set_market(item, qty)

    def set_shed(seat, item, qty):
        state[seat].observation.private["shed"][item] = qty
        game.set_shed(seat, item, qty)

    if case == "simultaneous_buy":
        for seat in (0, 1):
            actions[seat]["market"] = [["BUY_PRODUCT", "WHEAT", 2]]
    elif case == "partial_fill":
        first = K.market_price("WHEAT", 9999)
        obs.farms[0]["money"] = first
        game.set_money(0, first)
        actions[0]["market"] = [["BUY_PRODUCT", "WHEAT", 5]]
    elif case == "full_shed":
        set_shed(0, "WHEAT", 100)
        actions[0]["market"] = [["BUY_PRODUCT", "WHEAT", 5]]
    elif case == "price_floor":
        set_step(1)
        set_shed(0, "MELON", 3)
        set_market("MELON", 10400)
        actions[0]["market"] = [["SELL", "MELON", 3]]
    elif case == "duplicate_shops":
        set_step(4)
        obs.town["unlocked_shops"] = ["PET_CAFE", "PET_CAFE"]
        game.set_shops(["PET_CAFE", "PET_CAFE"])
    elif case == "hire_reset":
        set_step(23)
        actions[0]["market"] = [["HIRE"]]
    elif case == "competing_seeds":
        state[0].observation.private["seeds"]["CARROT"] = 1
        game.set_seed(0, "CARROT", 1)
        obs.farms[0]["hands"].append([4, 4])
        state[0].observation.private["inventories"].append({})
        game.set_worker(0, 1, 4, 4)
        actions[0]["farmer"] = ["PLANT", "CARROT"]
        actions[0]["hands"] = [["PLANT", "CARROT"]]
    elif case == "maintenance":
        set_step(23)
        obs.farms[0]["tiles"][4][4] = K._new_plant("CARROT", 0, 24)
        game.set_plant(0, 4, 4, "CARROT", 1)
        obs.farms[0]["tiles"][3][4] = K._new_animal("GOOSE", 0)
        obs.farms[0]["tiles"][3][4]["consecutive_unfed"] = 1
        game.set_animal(0, 4, 3, "GOOSE", 1)
    elif case == "terminal_sale":
        set_step(718)
        set_shed(0, "CARROT", 5)
        actions[0]["market"] = [["SELL", "CARROT", 5]]

    for seat in (0, 1):
        state[seat].action = actions[seat]
    K.interpreter(state, env)
    game.step(*actions)
    current = game.observe(0)
    assert current["market"]["inventory"] == obs.market["inventory"]
    for seat in (0, 1):
        assert game.money(seat) == obs.farms[seat]["money"]
        assert game.observe(seat)["private"]["shed"] == state[seat].observation.private["shed"]
    if case == "price_floor":
        assert current["market"]["inventory"]["MELON"] == 10400
    if case == "competing_seeds":
        assert obs.farms[0]["tiles"][4][4] is None
    if case == "maintenance":
        assert obs.farms[0]["tiles"][4][4]["kind"] == "WEED"
        assert not obs.farms[0]["tiles"][3][4].get("animal")
    game.close()
