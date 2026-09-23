import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent / 'main.py'


def load_module():
    spec = importlib.util.spec_from_file_location('agent_fixed_test', PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_obs(*, step=25, shed=None, inventory=None, prices=None, farmer=(4, 4)):
    shed = dict(shed or {})
    inventory = dict(inventory or {})
    prices = dict(prices or {})
    tile_row = [None] * 10
    tiles = [list(tile_row) for _ in range(10)]
    farms = [
        {'money': 1000, 'tiles': tiles, 'farmer': list(farmer), 'hands': [],
         'unlocked_quadrants': ['NW'], 'hires_today': 0},
        {'money': 1000, 'tiles': tiles, 'farmer': [0, 0], 'hands': [],
         'unlocked_quadrants': ['NW'], 'hires_today': 0},
    ]
    return {
        'step': step,
        'player': 0,
        'farms': farms,
        'private': {'shed': shed, 'seeds': {}, 'inventories': [{}]},
        'market': {'inventory': inventory, 'prices': prices},
        'town': {'unlocked_shops': ['BAKERY', 'ICE_CREAM_SHOP']},
    }


def test_route_bandit_persists_after_step_144():
    m = load_module()
    for shops in m._RL_CONTEXT_POLICY:
        obs = make_obs(step=144)
        obs['town']['unlocked_shops'] = list(shops)
        parent_state = {}
        assert m._RL_CONTEXT_PARENT_ROUTER(obs, 144, parent_state) == 105

        state = {}
        assert m._IMPL.chassis.router(obs, 144, state) == 107
        obs['step'] = 145
        assert m._IMPL.chassis.router(obs, 145, state) == 107
        assert state['route'] == 107


def test_all_products_obey_marginal_floor():
    m = load_module()
    # These were bulk-sold before the fix even after the marginal price crossed
    # the advertised 50% floor.
    assert m._sub44_safe_sale('STRAWBERRY', 100, 60, 10000)[0] == 32
    assert m._sub44_safe_sale('WOOL', 100, 100, 10000)[0] == 42
    assert m._sub44_safe_sale('MILK', 100, 140, 10000)[0] == 10


def test_sub44_emits_only_safe_strawberry_prefix():
    m = load_module()
    parent = {'farmer': ['PASS'], 'hands': [], 'market': []}
    m._SUB40C_PARENT = lambda observation, configuration=None: {
        'farmer': list(parent['farmer']), 'hands': [], 'market': []
    }
    obs = make_obs(
        shed={'STRAWBERRY': 100},
        inventory={'STRAWBERRY': 10000},
        prices={'STRAWBERRY': 120},
    )
    out = m.agent(obs)
    assert out['market'] == [['SELL', 'STRAWBERRY', 32]]


def test_sub44_uses_post_unit_projected_shed():
    m = load_module()
    m._SUB40C_PARENT = lambda observation, configuration=None: {
        'farmer': ['PICKUP', 'STRAWBERRY', 10], 'hands': [], 'market': []
    }
    obs = make_obs(
        shed={'STRAWBERRY': 10},
        inventory={'STRAWBERRY': 10000},
        prices={'STRAWBERRY': 120},
    )
    out = m.agent(obs)
    assert out['market'] == []


def test_sub44_overlay_failure_returns_parent_action():
    m = load_module()
    parent = {'farmer': ['PASS'], 'hands': [], 'market': None}
    m._SUB40C_PARENT = lambda observation, configuration=None: parent
    before = m._SUB44_REPORT['sub44_errors']
    out = m.agent(make_obs())
    assert out is parent
    assert m._SUB44_REPORT['sub44_errors'] == before + 1
