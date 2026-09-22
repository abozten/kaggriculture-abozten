"""Submission 40 current layer: bootstrap."""
from ..legacy import sub39_runtime as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith('__')})

# KAGGLE_BODY_START
_SUB39_PARENT = agent
del agent

# Re-raise masked layer errors during development. Keep False in the
# competition build so a bad turn reverts to the parent action instead of
# crashing the episode.
DEBUG = False

_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 144, 710, 40
_PUMP_ROOM = 10
# Per-product sale floors as a fraction of base price. Premium goods with
# linear/sq glut curves (MILK, STRAWBERRY, WOOL, MELON) crash to the $1 floor
# on modest gluts, so selling them at 30% of base locks in crash prices
# (loss ep.112014364: 246 STRAW @ $49 vs opp 81 @ $113; 188 MILK @ $55 vs
# opp 121 @ $66). Staples with log/sqrt/hinge glut curves keep the old floor.
_SALE_FLOOR_FRAC = {
    'MILK': 0.65, 'STRAWBERRY': 0.65, 'WOOL': 0.55, 'MELON': 0.55,
}
_PUMP_CONSUMERS = ('BAKERY', 'BRUNCH_SPOT', 'FARMERS_MARKET', 'ICE_CREAM_SHOP', 'PIZZA_SHOP')
_SUB39_ACCESS = ((4, 4), (5, 4), (4, 5), (5, 5))
_EQ_ITEMS = frozenset(("CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"))
_BASE_PRICES = {k: v['base'] for k, v in _R37_MARKET_PARAMS.items()}

_MPC_STATES = {}
_SUB40C_REPORT = {
    'pump_buys': 0, 'pump_units': 0, 'pump_skips': 0,
    'unwind_sells': 0, 'unwind_units': 0, 'unwind_evictions': 0,
    'animal_repairs': 0, 'perishable_deposits': 0,
    'merged_sales': 0, 'seed_shortfalls': 0, 'mpc_errors': 0,
    'must_execute_count': 0, 'must_execute_overflow': 0,
    'critical_admitted': 0, 'critical_deferred': 0,
    'optional_admitted': 0, 'optional_deferred': 0,
    'q_star_optimizations': 0, 'dependency_dag_edges': 0,
    'infeasible_buys_pruned': 0,
}

_EXACT_MARKET_PARAMS = {
    'CARROT': {'I0': 10000, 'T': 450, 'above_func': 'sqrt', 'above_target': 0.7, 'base': 35, 'below_func': 'hinge', 'below_target': 1.0},
    'EGG': {'I0': 10000, 'T': 332, 'above_func': 'log', 'above_target': 0.2, 'base': 50, 'below_func': 'hinge', 'below_target': 0.4},
    'FERTILIZER': {'I0': 10000, 'T': 200, 'above_func': 'linear', 'above_target': 0.4, 'base': 100, 'below_func': 'linear', 'below_target': 0.4},
    'MELON': {'I0': 10000, 'T': 300, 'above_func': 'sq', 'above_target': 3.6, 'base': 250, 'below_func': 'log', 'below_target': 0.2},
    'MILK': {'I0': 10000, 'T': 122, 'above_func': 'linear', 'above_target': 1.6, 'base': 160, 'below_func': 'sqrt', 'below_target': 0.6},
    'STRAWBERRY': {'I0': 10000, 'T': 100, 'above_func': 'linear', 'above_target': 1.6, 'base': 120, 'below_func': 'sqrt', 'below_target': 0.7},
    'TOMATO': {'I0': 10000, 'T': 200, 'above_func': 'sqrt', 'above_target': 0.6, 'base': 60, 'below_func': 'hinge', 'below_target': 0.4},
    'WHEAT': {'I0': 10000, 'T': 400, 'above_func': 'log', 'above_target': 0.2, 'base': 25, 'below_func': 'sqrt', 'below_target': 0.8},
    'WOOL': {'I0': 10000, 'T': 105, 'above_func': 'sq', 'above_target': 3.2, 'base': 200, 'below_func': 'log', 'below_target': 0.2},
}

_EXACT_SHOPS = {
    'BAKERY': ('EGG', 'WHEAT'),
    'PIZZA_SHOP': ('MILK', 'TOMATO', 'WHEAT'),
    'BRUNCH_SPOT': ('EGG', 'WHEAT', 'STRAWBERRY'),
    'YARN_STORE': ('WOOL',),
    'ICE_CREAM_SHOP': ('STRAWBERRY', 'MILK', 'WHEAT'),
    'PET_CAFE': ('CARROT',),
    'SMOOTHIE_SHOP': ('STRAWBERRY', 'MILK'),
    'FARMERS_MARKET': ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY'),
}

_EXACT_TOWN_CENTER_PRODUCTS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL')
_ALL_PRODUCTS = ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER')

PRIORITY_SURVIVAL = 1000
PRIORITY_CONFIRMED_PUMP_UNWIND = 900
PRIORITY_LIQUIDITY = 800
PRIORITY_CAPACITY = 700
PRIORITY_ROUTE_BUY = 400
PRIORITY_PROFIT_SELL = 300
PRIORITY_PUMP_ENTRY = 200
PRIORITY_OPTIONAL_BUY = 100


