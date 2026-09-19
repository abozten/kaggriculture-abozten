"""Unit and behavioral tests for Submission 31."""
import copy
import json
import unittest
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__


def engine():
    path = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
    ns = {'__file__': str(path), 'resolve_episode_seed': lambda env: env.info['seed']}
    exec(compile(path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', ''), str(path), 'exec'), ns)
    return ns


def load(name, alias):
    path = ROOT / 'submissions' / name / 'main.py'
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Sub31Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Build submission_31 if not already built
        import sys
        sys.path.insert(0, str(HERE))
        from build_sub31 import build
        build('submission_31')

    def setUp(self):
        self.g = engine()
        self.m = load('submission_31', 'tested_sub31')
        self.env = Attr(configuration=Attr(episodeSteps=720), info={'seed': 42}, done=False)
        self.state = [Attr(observation=Attr(step=0), action={}, status='ACTIVE', reward=0) for _ in (0, 1)]
        self.g['_initialize'](self.state, self.env)

    def guarded(self, action):
        self.m._SUB31_PARENT = lambda obs, cfg: copy.deepcopy(action)
        return self.m.agent(self.state[0].observation, self.env.configuration)

    def test_shortage_preserves_one_plant(self):
        """When 2 units want to plant MELON but only 1 seed is available, exactly 1 succeeds."""
        o = self.state[0].observation
        f = o.farms[0]
        f['hands'] = [[3, 4]]
        o.private['inventories'].append({})
        o.private['seeds']['MELON'] = 1
        self.state[0].action = self.guarded({'farmer': ['PLANT', 'MELON'], 'hands': [['PLANT', 'MELON']], 'market': []})
        self.g['interpreter'](self.state, self.env)
        self.assertEqual(f['tiles'][4][4]['crop'], 'MELON')
        self.assertIsNone(f['tiles'][4][3])

    def test_duplicate_sales_merged(self):
        """Duplicate SELL orders for the same commodity are merged into a single order."""
        o = self.state[0].observation
        o.step = 300
        o.private['shed']['STRAWBERRY'] = 50
        action = {'farmer': ['PASS'], 'hands': [], 'market': [['SELL', 'STRAWBERRY', 10], ['SELL', 'STRAWBERRY', 15]]}
        result = self.m._sub31_controller(o, action, self.m._sub31_state(o))
        berry_sells = [x for x in result['market'] if x[:2] == ['SELL', 'STRAWBERRY']]
        self.assertEqual(len(berry_sells), 1)
        self.assertEqual(berry_sells[0][2], 25)

    def test_redundant_sells_pruned_when_shed_empty(self):
        """SELL orders for items with 0 shed stock and no incoming deposits are pruned."""
        o = self.state[0].observation
        o.step = 300
        o.private['shed']['WOOL'] = 0
        action = {'farmer': ['PASS'], 'hands': [], 'market': [['SELL', 'WOOL', 10]]}
        result = self.m._sub31_controller(o, action, self.m._sub31_state(o))
        wool_sells = [x for x in result['market'] if x[:2] == ['SELL', 'WOOL']]
        self.assertEqual(len(wool_sells), 0)

    def test_idle_deposit_near_shed(self):
        """An idle unit standing on a shed access tile deposits carried goods."""
        o = self.state[0].observation
        o.step = 400
        f = o.farms[0]
        f['farmer'] = [4, 4]  # Shed access tile
        o.private['inventories'][0]['MILK'] = 3
        action = {'farmer': ['PASS'], 'hands': [], 'market': []}
        result = self.m._sub31_controller(o, action, self.m._sub31_state(o))
        self.assertEqual(result['farmer'], ['PLACE', 'MILK', 3])

    def test_weed_blocked_animal_repair(self):
        """When placing an animal on a tile with a weed, the unit digs the weed first."""
        o = self.state[0].observation
        f = o.farms[0]
        f['farmer'] = [2, 2]
        f['tiles'][2][2] = {'kind': 'WEED'}
        o.private['inventories'][0]['COW'] = 1
        action = {'farmer': ['PLACE', 'COW'], 'hands': [], 'market': []}
        result = self.m._sub31_controller(o, action, self.m._sub31_state(o))
        self.assertEqual(result['farmer'], ['DIG'])

    def test_wheat_pump_generates_buy_and_sell(self):
        """Wheat pump triggers at step % 4 == 0 and sells at step % 4 == 1."""
        o = self.state[0].observation
        o.step = 400  # step % 4 == 0, >= 360
        o.town['unlocked_shops'] = ['BAKERY', 'PIZZA_SHOP']
        o.farms[0]['money'] = 10000
        o.private['shed'] = {}
        o.private['inventories'] = [{}]
        action = {'farmer': ['PASS'], 'hands': [], 'market': []}
        state = self.m._sub31_state(o)
        
        # Step 400: BUY
        res1 = self.m._sub31_pump(o, action, state)
        pump_buys = [x for x in res1['market'] if x[:2] == ['BUY_PRODUCT', 'WHEAT']]
        self.assertEqual(len(pump_buys), 1)
        qty = pump_buys[0][2]
        self.assertGreater(qty, 0)
        
        # Step 401: SELL
        o.step = 401
        o.private['shed']['WHEAT'] = qty
        res2 = self.m._sub31_pump(o, {'farmer': ['PASS'], 'hands': [], 'market': []}, state)
        pump_sells = [x for x in res2['market'] if x[:2] == ['SELL', 'WHEAT']]
        self.assertEqual(len(pump_sells), 1)
        self.assertEqual(pump_sells[0][2], qty)


if __name__ == '__main__':
    unittest.main()
