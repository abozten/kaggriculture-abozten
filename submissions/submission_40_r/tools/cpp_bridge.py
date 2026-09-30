"""ctypes bridge to the exact local C++ Kaggriculture game engine."""
from __future__ import annotations

import ctypes as C
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEMS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL",
         "FERTILIZER", "GOOSE", "COW", "SHEEP")
OPS = ("PASS", "NORTH", "SOUTH", "EAST", "WEST", "PICKUP", "DROP", "PLACE",
       "PLANT", "WATER", "HARVEST", "FERTILIZE", "DIG", "BUILD_COOP",
       "BUILD_PASTURE", "FEED", "COLLECT_FERTILIZER", "CARE")
MARKET_OPS = ("", "HIRE", "BUY_LAND", "BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "SELL")
SHOPS = ("BAKERY", "BRUNCH_SPOT", "FARMERS_MARKET", "ICE_CREAM_SHOP", "PET_CAFE",
         "PIZZA_SHOP", "SMOOTHIE_SHOP", "YARN_STORE")


def encode(action):
    units = [action.get("farmer") or ["PASS"], *(action.get("hands") or [])]
    orders = action.get("market") or []
    u = (C.c_int * max(3, 3 * len(units)))()
    m = (C.c_int * max(3, 3 * len(orders)))()
    for i, command in enumerate(units):
        u[3 * i] = OPS.index(command[0]) if command and command[0] in OPS else 18
        u[3 * i + 1] = ITEMS.index(command[1]) if len(command) > 1 and command[1] in ITEMS else 255
        u[3 * i + 2] = int(command[2]) if len(command) > 2 else 1
    for i, command in enumerate(orders):
        m[3 * i] = MARKET_OPS.index(command[0]) if command and command[0] in MARKET_OPS else 0
        m[3 * i + 1] = ITEMS.index(command[1]) if len(command) > 1 and command[1] in ITEMS else 255
        m[3 * i + 2] = int(command[2]) if len(command) > 2 else 1
    return u, len(units), m, len(orders)


class CppGame:
    def __init__(self, seed):
        self.lib = C.CDLL(str(HERE / "cpp_bridge.dll"))
        p = C.c_void_p
        self.lib.bridge_create.argtypes = [C.c_uint64]
        self.lib.bridge_create.restype = p
        self.lib.bridge_destroy.argtypes = [p]
        self.lib.bridge_reset.argtypes = [p, C.c_uint64]
        self.lib.bridge_done.argtypes = [p]
        self.lib.bridge_done.restype = C.c_int
        self.lib.bridge_money.argtypes = [p, C.c_int]
        self.lib.bridge_money.restype = C.c_double
        self.lib.bridge_set_step.argtypes = [p, C.c_int]
        self.lib.bridge_set_money.argtypes = [p, C.c_int, C.c_double]
        self.lib.bridge_set_market.argtypes = [p, C.c_int, C.c_int]
        self.lib.bridge_set_shed.argtypes = [p, C.c_int, C.c_int, C.c_int]
        self.lib.bridge_set_seed.argtypes = [p, C.c_int, C.c_int, C.c_int]
        self.lib.bridge_set_worker.argtypes = [p, C.c_int, C.c_int, C.c_int, C.c_int]
        self.lib.bridge_set_shops.argtypes = [p, C.POINTER(C.c_int), C.c_int]
        self.lib.bridge_set_plant.argtypes = [p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int]
        self.lib.bridge_set_animal.argtypes = [p, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int]
        self.lib.bridge_metrics.argtypes = [p, C.c_int]
        self.lib.bridge_metrics.restype = C.c_char_p
        self.lib.bridge_observe.argtypes = [p, C.c_int]
        self.lib.bridge_observe.restype = C.c_char_p
        ints = C.POINTER(C.c_int)
        self.lib.bridge_step.argtypes = [p, ints, C.c_int, ints, C.c_int, ints, C.c_int, ints, C.c_int]
        self.lib.bridge_noops.argtypes = [p, C.c_int, ints, C.c_int, ints]
        self.lib.bridge_encode.argtypes = [p, C.c_int, C.c_int, C.POINTER(C.c_int8),
                                           C.POINTER(C.c_float), C.POINTER(C.c_int16),
                                           C.POINTER(C.c_int)]
        self.handle = self.lib.bridge_create(int(seed))
        if not self.handle:
            raise RuntimeError("C++ game creation failed")

    def reset(self, seed):
        self.lib.bridge_reset(self.handle, int(seed))

    def observe(self, seat):
        return json.loads(self.lib.bridge_observe(self.handle, seat))

    def encode_features(self, seat, style):
        import numpy as np
        grid = (C.c_int8 * 1400)()
        glob = (C.c_float * 184)()
        units = (C.c_int16 * (40 * 15))()
        n_units = C.c_int()
        self.lib.bridge_encode(self.handle, int(seat), int(style), grid, glob, units,
                               C.byref(n_units))
        g = np.ctypeslib.as_array(grid).reshape(14, 10, 10).copy()
        v = np.ctypeslib.as_array(glob).copy()
        u = np.ctypeslib.as_array(units)[:n_units.value * 15].reshape(n_units.value, 15).copy()
        return g, v, u

    def step(self, left, right):
        u0, nu0, m0, nm0 = encode(left)
        u1, nu1, m1, nm1 = encode(right)
        self.lib.bridge_step(self.handle, u0, nu0, m0, nm0, u1, nu1, m1, nm1)

    def noops(self, seat, action):
        units, n, _, _ = encode(action)
        out = (C.c_int * max(1, n))()
        self.lib.bridge_noops(self.handle, int(seat), units, n, out)
        return [bool(out[i]) for i in range(n)]

    def money(self, seat):
        return self.lib.bridge_money(self.handle, seat)

    def set_step(self, step):
        self.lib.bridge_set_step(self.handle, step)

    def set_money(self, seat, money):
        self.lib.bridge_set_money(self.handle, seat, money)

    def set_market(self, item, inventory):
        self.lib.bridge_set_market(self.handle, ITEMS.index(item), inventory)

    def set_shed(self, seat, item, qty):
        self.lib.bridge_set_shed(self.handle, seat, ITEMS.index(item), qty)

    def set_seed(self, seat, item, qty):
        self.lib.bridge_set_seed(self.handle, seat, ITEMS.index(item), qty)

    def set_worker(self, seat, unit, x, y):
        self.lib.bridge_set_worker(self.handle, seat, unit, x, y)

    def set_shops(self, shops):
        ids = [SHOPS.index(name) for name in shops]
        arr = (C.c_int * max(1, len(ids)))(*ids)
        self.lib.bridge_set_shops(self.handle, arr, len(ids))

    def set_plant(self, seat, x, y, crop, dry):
        self.lib.bridge_set_plant(self.handle, seat, x, y, ITEMS.index(crop), dry)

    def set_animal(self, seat, x, y, animal, dry):
        self.lib.bridge_set_animal(self.handle, seat, x, y, ITEMS.index(animal), dry)

    def metrics(self, seat):
        return json.loads(self.lib.bridge_metrics(self.handle, seat))

    def done(self):
        return bool(self.lib.bridge_done(self.handle))

    def close(self):
        if getattr(self, "handle", None):
            self.lib.bridge_destroy(self.handle)
            self.handle = None

    def __del__(self):
        self.close()
