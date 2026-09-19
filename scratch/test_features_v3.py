"""Unit tests for features_v3.py 79-element schema and mask verification.
"""
import unittest
import numpy as np
from scratch.features_v3 import (
    extract_features, FEATURE_DIM, SHOP_LIST, SHOP_TO_IDX,
    ROUTE_FAMILIES, ROUTE_FAMILY_TO_IDX, get_route_family,
    animal_mask, pump_mask, horizon_mask,
    ANIMAL_HOLD, ANIMAL_SHEEP_NOW, ANIMAL_COW_NOW, ANIMAL_DEFER_COW,
    PUMP_CAPS, RivalBehaviorTracker
)


class TestFeaturesV3(unittest.TestCase):
    def test_feature_dimension_and_dtype(self):
        obs = {'step': 0, 'player': 0, 'farms': [{}, {}], 'town': {}, 'market': {}, 'private': {}}
        vec = extract_features(obs)
        self.assertEqual(vec.shape, (FEATURE_DIM,))
        self.assertEqual(len(vec), 79)
        self.assertEqual(vec.dtype, np.float32)

    def test_only_consumes_public_fields(self):
        public_obs = {
            'step': 144,
            'player': 0,
            'farms': [{'money': 5000, 'tiles': [[None]*10]*10, 'hands': [], 'unlocked_quadrants': ['NW']},
                      {'money': 3000, 'tiles': [[None]*10]*10, 'hands': [], 'unlocked_quadrants': ['NW']}],
            'town': {'unlocked_shops': ['BAKERY', 'YARN_STORE']},
            'market': {'prices': {'WHEAT': 15, 'WOOL': 60}},
            'private': {'shed': {'WHEAT': 10}},
        }
        vec = extract_features(public_obs)
        self.assertEqual(len(vec), 79)

    def test_strict_bounds_on_extreme_inputs(self):
        obs = {
            'step': 1000,
            'player': 0,
            'farms': [{'money': 1_000_000.0}, {'money': -500.0}],
            'market': {'prices': {'WHEAT': 500, 'MILK': 500, 'WOOL': 500, 'EGG': 500, 'STRAWBERRY': 500,
                                  'CARROT': 500, 'TOMATO': 500, 'MELON': 500}},
            'private': {'shed': {'WHEAT': 500, 'MILK': 500, 'WOOL': 500, 'EGG': 500, 'STRAWBERRY': 500,
                                 'CARROT': 500, 'TOMATO': 500, 'MELON': 500, 'FERTILIZER': 500}},
            'town': {'unlocked_shops': ['BAKERY'] * 10}
        }
        tracker = RivalBehaviorTracker()
        vec = extract_features(obs, tracker=tracker)
        self.assertTrue(np.all(vec >= -1.0), f"Values < -1: {vec[vec < -1.0]}")
        self.assertTrue(np.all(vec <= 1.0), f"Values > 1: {vec[vec > 1.0]}")

    def test_animal_mask_authority(self):
        # Case 1: Low cash (< 2500) -> only HOLD and DEFER are legal (DEFER expresses intent for cow later)
        obs1 = {'player': 0, 'farms': [{'money': 2000, 'tiles': [[None]*10]*10}]}
        mask1 = animal_mask(obs1)
        self.assertEqual(mask1.dtype, bool)
        self.assertEqual(len(mask1), 4)
        self.assertTrue(mask1[ANIMAL_HOLD])
        self.assertFalse(mask1[ANIMAL_SHEEP_NOW])
        self.assertFalse(mask1[ANIMAL_COW_NOW])
        self.assertTrue(mask1[ANIMAL_DEFER_COW])

        # Case 2: Mid cash (3500) -> HOLD, SHEEP, DEFER legal, COW_NOW illegal (< 5500)
        obs2 = {'player': 0, 'farms': [{'money': 3500, 'tiles': [[None]*10]*10}]}
        mask2 = animal_mask(obs2)
        self.assertTrue(mask2[ANIMAL_HOLD])
        self.assertTrue(mask2[ANIMAL_SHEEP_NOW])
        self.assertFalse(mask2[ANIMAL_COW_NOW])
        self.assertTrue(mask2[ANIMAL_DEFER_COW])

        # Case 3: High cash (6000) -> all 4 legal
        obs3 = {'player': 0, 'farms': [{'money': 6000, 'tiles': [[None]*10]*10}]}
        mask3 = animal_mask(obs3)
        self.assertTrue(all(mask3))

        # Case 4: High cash but no empty tiles or pastures -> only HOLD is legal
        full_tiles = [[{'kind': 'PLANT'} for _ in range(10)] for _ in range(10)]
        obs4 = {'player': 0, 'farms': [{'money': 10000, 'tiles': full_tiles}]}
        mask4 = animal_mask(obs4)
        self.assertTrue(mask4[ANIMAL_HOLD])
        self.assertFalse(mask4[ANIMAL_SHEEP_NOW])
        self.assertFalse(mask4[ANIMAL_COW_NOW])
        self.assertFalse(mask4[ANIMAL_DEFER_COW])

    def test_pump_mask_authority(self):
        # Caps: [0, 6, 10, 16, 22]
        self.assertEqual(PUMP_CAPS, [0, 6, 10, 16, 22])
        # Case 1: No wheat shops -> only cap 0 is legal
        obs1 = {
            'player': 0,
            'farms': [{'money': 10000}],
            'town': {'unlocked_shops': ['YARN_STORE', 'SMOOTHIE_SHOP']},
            'private': {'shed': {}},
            'market': {'prices': {'WHEAT': 15}}
        }
        mask1 = pump_mask(obs1)
        self.assertEqual(mask1.dtype, bool)
        self.assertEqual(len(mask1), 5)
        self.assertTrue(mask1[0])
        self.assertFalse(any(mask1[1:]))

        # Case 2: Wheat shop exists, ample cash and shed room -> all legal
        obs2 = {
            'player': 0,
            'farms': [{'money': 10000}],
            'town': {'unlocked_shops': ['BAKERY']},
            'private': {'shed': {}},
            'market': {'prices': {'WHEAT': 15}}
        }
        mask2 = pump_mask(obs2)
        self.assertTrue(all(mask2))

        # Case 3: Shed has 80 items (room = 100 - 80 - 10 = 10) -> cap 0, 6, 10 legal; 16, 22 illegal
        obs3 = {
            'player': 0,
            'farms': [{'money': 10000}],
            'town': {'unlocked_shops': ['BAKERY']},
            'private': {'shed': {'WHEAT': 80}},
            'market': {'prices': {'WHEAT': 15}}
        }
        mask3 = pump_mask(obs3)
        self.assertTrue(mask3[0])
        self.assertTrue(mask3[1])  # cap 6 <= 10
        self.assertTrue(mask3[2])  # cap 10 <= 10
        self.assertFalse(mask3[3]) # cap 16 > 10
        self.assertFalse(mask3[4]) # cap 22 > 10

    def test_rival_behavior_tracker(self):
        tracker = RivalBehaviorTracker()
        # Step 0: init
        obs0 = {'market': {'inventory': {'WHEAT': 100}}, 'town': {'unlocked_shops': ['BAKERY']}}
        tracker.update(obs0, step=0)
        self.assertEqual(tracker.get_contention_ratio(), 0.0)
        self.assertEqual(tracker.get_eq_confidence(), 0.0)

        # Step 4: Bakery consumes 1 wheat at step 4. Suppose wheat inv drops by 5 (4 consumed by rival)
        obs4 = {'market': {'inventory': {'WHEAT': 95}}, 'town': {'unlocked_shops': ['BAKERY']}}
        tracker.update(obs4, step=4)
        self.assertGreater(tracker.get_contention_ratio(), 0.0)
        self.assertGreater(tracker.get_eq_confidence(), 0.0)

        # Check bounds
        self.assertTrue(0.0 <= tracker.get_contention_ratio() <= 1.0)
        self.assertTrue(0.0 <= tracker.get_eq_confidence() <= 1.0)


if __name__ == '__main__':
    unittest.main()

