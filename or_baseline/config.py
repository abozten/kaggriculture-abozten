"""
Configuration and game constants for Kaggriculture OR baseline.
"""

BOARD_SIZE = 10
TURNS_PER_DAY = 24
TOTAL_DAYS = 30
EPISODE_STEPS = 720
STARTING_MONEY = 3000
SHED_CAPACITY = 100

CROPS = {
    "WHEAT": {
        "seed": 10,
        "first_yield_day": 2,
        "max_yield_day": 4,
        "interval": 0,
        "max_yield": 6,
        "unfert_max_yield": 4,
        "ongoing": False,
        "base_price": 25,
    },
    "CARROT": {
        "seed": 20,
        "first_yield_day": 2,
        "max_yield_day": 3,
        "interval": 0,
        "max_yield": 4,
        "unfert_max_yield": 3,
        "ongoing": False,
        "base_price": 35,
    },
    "TOMATO": {
        "seed": 50,
        "first_yield_day": 8,
        "max_yield_day": 8,
        "interval": 1,
        "max_yield": 4,
        "unfert_max_yield": 4,
        "ongoing": True,
        "base_price": 60,
    },
    "STRAWBERRY": {
        "seed": 100,
        "first_yield_day": 10,
        "max_yield_day": 10,
        "interval": 2,
        "max_yield": 4,
        "unfert_max_yield": 4,
        "ongoing": True,
        "base_price": 120,
    },
    "MELON": {
        "seed": 80,
        "first_yield_day": 10,
        "max_yield_day": 12,
        "interval": 0,
        "max_yield": 6,
        "unfert_max_yield": 6,
        "ongoing": False,
        "base_price": 250,
    },
}

ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP", "first_yield_day": 4, "interval": 1, "max_held": 4, "product": "EGG"},
    "COW": {"cost": 400, "structure": "PASTURE", "first_yield_day": 8, "interval": 2, "max_held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first_yield_day": 6, "interval": 3, "max_held": 6, "product": "WOOL"},
}

PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]

LAND_ORDER = ["NE", "SW", "SE"]
LAND_PRICES = [1000, 2000, 4000]

QUADRANT_RANGES = {
    "NW": (range(0, 5), range(0, 5)),
    "NE": (range(5, 10), range(0, 5)),
    "SW": (range(0, 5), range(5, 10)),
    "SE": (range(5, 10), range(5, 10)),
}

SHED_ACCESS_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]

# Designated coop cluster slots in NW quadrant immediately adjacent to the shed
COOP_SLOTS = [(3, 4), (4, 3), (3, 3), (2, 4)]

# Town shops demand profile
SHOPS = {
    "BAKERY": ["EGG", "WHEAT"],
    "PIZZA_SHOP": ["MILK", "TOMATO", "WHEAT"],
    "BRUNCH_SPOT": ["EGG", "WHEAT", "STRAWBERRY"],
    "YARN_STORE": ["WOOL"],
    "ICE_CREAM_SHOP": ["STRAWBERRY", "MILK", "WHEAT"],
    "PET_CAFE": ["CARROT"],
    "SMOOTHIE_SHOP": ["STRAWBERRY", "MILK"],
    "FARMERS_MARKET": ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY"],
}

def get_hire_cost(n_already_today: int, mult: int = 1) -> int:
    a, b = 1, 1
    for _ in range(n_already_today):
        a, b = b, a + b
    return mult * a

def get_quadrant(x: int, y: int, board_size: int = BOARD_SIZE) -> str:
    half = board_size // 2
    return ("N" if y < half else "S") + ("W" if x < half else "E")

def is_shed_adjacent(x: int, y: int) -> bool:
    return (x, y) in SHED_ACCESS_TILES
