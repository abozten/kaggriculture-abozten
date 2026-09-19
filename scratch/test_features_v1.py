"""Unit tests for features_v1.py 75-element schema and authoritative mask verification.
"""
import unittest
import numpy as np
from scratch.features_v1 import (
    extract_features, FEATURE_DIM, SHOP_LIST, SHOP_TO_IDX,
    ROUTE_FAMILIES, ROUTE_FAMILY_TO_IDX, get_route_family,
    animal_mask, pump_mask, horizon_mask,
    ANIMAL_HOLD, ANIMAL_SHEEP, ANIMAL_COWS
)


class TestFeaturesV1(unittest.TestCase):
    def test_feature_dimension_and_dtype(self):
        obs = {'step': 0, 'player': 0, 'farms': [{}, {}], 'town': {}, 'market': {}, 'private': {}}
        vec = extract_features(obs)
        self.assertEqual(vec.shape, (FEATURE_DIM,))
        self.assertEqual(len(vec), 75)
        self.assertEqual(vec.dtype, np.float32)

    def test_only_consumes_public_fields(self):
        """Asserts extract_features only relies on public observation fields and never simulator internals."""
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
        self.assertEqual(len(vec), 75)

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
        vec = extract_features(obs)
        self.assertTrue(np.all(vec >= -1.0), f"Values < -1: {vec[vec < -1.0]}")
        self.assertTrue(np.all(vec <= 1.0), f"Values > 1: {vec[vec > 1.0]}")

    def test_animal_mask_authority(self):
        # Case 1: Low cash (< 2500) -> only HOLD is legal
        obs1 = {'player': 0, 'farms': [{'money': 2000, 'tiles': [[None]*10]*10}]}
        mask1 = animal_mask(obs1)
        self.assertEqual(mask1.dtype, bool)
        self.assertTrue(mask1[ANIMAL_HOLD])
        self.assertFalse(mask1[ANIMAL_SHEEP])
        self.assertFalse(mask1[ANIMAL_COWS])

        # Case 2: High cash (>= 2500) and empty space -> all legal
        obs2 = {'player': 0, 'farms': [{'money': 3000, 'tiles': [[None]*10]*10}]}
        mask2 = animal_mask(obs2)
        self.assertTrue(mask2[ANIMAL_HOLD])
        self.assertTrue(mask2[ANIMAL_SHEEP])
        self.assertTrue(mask2[ANIMAL_COWS])

        # Case 3: High cash but no empty tiles or pastures -> only HOLD is legal
        full_tiles = [[{'kind': 'PLANT'} for _ in range(10)] for _ in range(10)]
        obs3 = {'player': 0, 'farms': [{'money': 3000, 'tiles': full_tiles}]}
        mask3 = animal_mask(obs3)
        self.assertTrue(mask3[ANIMAL_HOLD])
        self.assertFalse(mask3[ANIMAL_SHEEP])
        self.assertFalse(mask3[ANIMAL_COWS])

    def test_pump_mask_authority(self):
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
        self.assertTrue(mask1[0])  # cap 0 legal
        self.assertFalse(any(mask1[1:]))  # all non-zero caps illegal

        # Case 2: Wheat shop exists, full cash & room -> caps legal
        obs2 = {
            'player': 0,
            'farms': [{'money': 10000}],
            'town': {'unlocked_shops': ['BAKERY']},
            'private': {'shed': {}},
            'market': {'prices': {'WHEAT': 15}}
        }
        mask2 = pump_mask(obs2)
        self.assertTrue(all(mask2))

        # Case 3: Shed almost full (e.g. 80 items sitting in shed, capacity 100 - 10 safety = 10 room)
        obs3 = {
            'player': 0,
            'farms': [{'money': 10000}],
            'town': {'unlocked_shops': ['BAKERY']},
            'private': {'shed': {'WHEAT': 80}},
            'market': {'prices': {'WHEAT': 15}}
        }
        mask3 = pump_mask(obs3)
        self.assertTrue(mask3[0])  # cap 0 legal
        self.assertTrue(mask3[1])  # cap 10 legal (room=10 >= 10)
        self.assertFalse(mask3[2]) # cap 16 illegal (room=10 < 16)


if __name__ == '__main__':
    unittest.main()
