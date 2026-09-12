"""Price-aware market overlay bolted onto a public route chassis.

This is submission 9's wrapper generalised. The three public agents in this repo
(ahmetberat v31, prvsiyan frontier/econ, Gluzdov two-coins) all descend from
yhay81's shop router and expose the same surface -- `FarmView`, `projected_shed`,
`MAX_ORDERS`, `LAST_STEP`, and a `_POLICY` holding the replayed tapes -- so one
wrapper can sit on any of them and be A/B'd against each.

The chassis file is vendored beside this module as `chassis_core.py` and is never
modified. This wrapper only *appends* SELL orders, into market slots the chassis
left free, for stock the chassis had already decided to hold. Any failure hands
back the chassis' own orders untouched.

What is new versus submission 9 is where the "supply is about to land" signal
comes from: `market_predictor.SupplyModel` blends the replayed tape with the
opponent's visible standing produce and a measured estimate of their realised
sales, instead of assuming the opponent is replaying our own tape.
"""
import copy
import hashlib
import importlib.util
import sys
from pathlib import Path

_SIBLINGS = ("chassis_core.py", "market_overlay.py", "market_predictor.py")


def _agent_dir():
    """Locate this agent's own directory without relying on ``__file__``.

    The competition runner loads an agent with ``exec(compile(src), {})``, so
    ``__file__`` is simply not defined and reading it raises NameError before the
    agent exists at all. ``co_filename`` carries the compiled path instead, but
    degrades to ``"<string>"`` when the runner compiles without one. Try each in
    turn and accept the first directory that actually holds the siblings.
    """
    candidates = []
    if "__file__" in globals():
        candidates.append(Path(globals()["__file__"]).resolve().parent)
    compiled = Path(_agent_dir.__code__.co_filename)
    if compiled.suffix == ".py":
        candidates.append(compiled.resolve().parent)
    candidates.append(Path.cwd())
    candidates.extend(Path(entry) for entry in sys.path if entry)
    for candidate in candidates:
        try:
            if all((candidate / name).is_file() for name in _SIBLINGS):
                return candidate
        except OSError:
            continue
    raise ImportError("cannot locate %s next to the agent" % ", ".join(_SIBLINGS))


_HERE = _agent_dir()
if str(_HERE) not in sys.path:
    # The two-coins chassis reads its own `actions.json` relative to sys.path.
    sys.path.insert(0, str(_HERE))


def _load_sibling(filename):
    """Import a sibling by path, under a name derived from that path.

    Several copies of an agent can share `sys.path` in a tournament runner, so a
    plain module name could bind to another copy's file.
    """
    path = _HERE / filename
    tag = hashlib.sha256(str(path).encode()).hexdigest()[:12]
    alias = "_kg10_" + filename[:-3] + "_" + tag
    if alias in sys.modules:
        return sys.modules[alias]
    spec = importlib.util.spec_from_file_location(alias, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


core = _load_sibling("chassis_core.py")
market_overlay = _load_sibling("market_overlay.py")
market_predictor = _load_sibling("market_predictor.py")

_CORE_AGENT = core.agent
MAX_ORDERS = getattr(core, "MAX_ORDERS", 10)
LAST_STEP = getattr(core, "LAST_STEP", 718)
_BRAINS = {}

# The two-coins chassis publishes `sale_horizon` as a setting, not a constant:
# its own `policy.py` builds the agent by assigning `module.SALE_HORIZON` from
# settings.json, and the notebook states 2 and 3 are "deliberately short
# alternatives, not universally optimal settings". Setting it here is that same
# supported configuration path, not a modification of the vendored policy.
SALE_HORIZON = 2


def _configure_chassis():
    import os

    horizon = os.environ.get("KG_SALE_HORIZON")
    value = SALE_HORIZON
    if horizon is not None:
        try:
            value = int(horizon)
        except ValueError:
            value = SALE_HORIZON
    if value in (1, 2, 3) and hasattr(core, "SALE_HORIZON"):
        core.SALE_HORIZON = value


def _warm_chassis():
    """Build the chassis' route table now rather than inside the first act.

    `kaggriculture` sets `actTimeout` to 1 second, and it applies to every act
    including the first. This chassis builds its `Policy` lazily on first call,
    and that constructor deep-copies all 13 719-turn tapes -- measured at ~730ms
    here, which leaves almost nothing in hand on slower hardware. Constructing it
    at import moves that cost out of the timed act; measured first act after this
    is ~2ms. It is the chassis' own constructor, called earlier, not a change to
    it. If anything about it moves, fall through and let the chassis build it
    lazily exactly as before.
    """
    try:
        if getattr(core, "_POLICY", "missing") is None:
            core._POLICY = core.Policy(_HERE)
    except Exception:
        pass


_configure_chassis()
_warm_chassis()


def _brain(player, step):
    """One brain per player, reset when a fresh episode starts on this process."""
    state = _BRAINS.get(player)
    if state is None or step == 0 or step < state[0]:
        state = [step, market_overlay.MarketBrain(), market_predictor.SupplyModel()]
        _BRAINS[player] = state
    state[0] = step
    return state[1], state[2]


def _our_tape(player):
    """The tape the chassis is currently replaying for this player, if any.

    The lineage split on how it stores this. The prvsiyan/Gluzdov agents keep a
    module-level `_POLICY` with `tapes` as a list and `players[p].plan` as an
    index; ahmetberat's v31 keeps `_IMPL.chassis` with `routes` as a dict and
    `players[p]["route"]` as its key. Support both, since the whole point of this
    wrapper is that it runs on any of them.
    """
    policy = getattr(core, "_POLICY", None)
    if policy is not None:
        state = getattr(policy, "players", {}).get(player)
        tapes = getattr(policy, "tapes", None)
        plan = getattr(state, "plan", None)
        if tapes and isinstance(plan, int) and 0 <= plan < len(tapes):
            return tapes[plan]

    impl = getattr(core, "_IMPL", None)
    chassis = getattr(impl, "chassis", None) or getattr(core, "chassis", None)
    if chassis is not None:
        routes = getattr(chassis, "routes", None) or {}
        state = (getattr(chassis, "players", {}) or {}).get(player) or {}
        route = state.get("route") if isinstance(state, dict) else None
        if route in routes:
            return routes[route]
    return None


def _apply(action, observation):
    """Append price-aware sells into the chassis action's free market slots."""
    tune = market_overlay.TUNE
    step = int(observation["step"])
    player = int(observation.get("player", 0))
    brain, supply = _brain(player, step)

    market = observation.get("market") or {}
    inventory = market.get("inventory") or {}
    prices = market.get("prices") or {}
    town = observation.get("town") or {}

    # Measure first: the estimate is wanted every step, including ones where the
    # overlay itself stands down, so the flow model is warm when it is needed.
    farms = observation.get("farms") or []
    opponent = farms[1 - player] if len(farms) > 1 else None
    supply.observe(inventory, town.get("unlocked_shops"), step, opponent)

    term = market_overlay.TERMINAL
    terminal = (term["on"] and step > tune["last_step"]
                and term["start"] <= step <= term["end"])
    if step > tune["last_step"] and not terminal:
        return  # LAST_STEP is the chassis' own full liquidation
    orders = action.get("market")
    if not isinstance(orders, list):
        return
    free_slots = MAX_ORDERS - len(orders)
    if free_slots <= 0:
        return
    if not brain.check_calibration(inventory, prices):
        return

    view = core.FarmView(observation)
    projected = core.projected_shed(action, view)
    if terminal:
        # No later price to protect and no route schedule left to wait for:
        # take whatever still clears the ramp's falling cutoff.
        brain.harvest(action, inventory, projected, free_slots, None,
                      frac=market_overlay.terminal_frac(step), glut_only=False)
        return
    pressure = supply.pressure(observation, _our_tape(player),
                               int(tune["frontrun_window"]), LAST_STEP)
    # `farms` is shared state, so the wealth gap is public and free to read.
    # The opponent's shed is not, which is why the gap is money, not inventory.
    own = (farms[player] or {}).get("money") if len(farms) > player else None
    rival = (opponent or {}).get("money") if opponent is not None else None
    tilt = market_overlay.rival_tilt(step, own, rival)
    distress = supply.distress(observation, opponent, step) if tune["aim"] else None
    brain.harvest(action, inventory, projected, free_slots, pressure,
                  distress=distress, tilt=tilt)


# --- dairy stop-loss -------------------------------------------------------
#
# The chassis route is a fixed tape: across 19 sampled league games it planted
# exactly 163 wheat / 31 carrot / 33 strawberry / 12 melon (stdev 0.00) and
# placed its eight cows on days [0,0,2,3,6,6,7,7] every single time, regardless
# of what the town turned out to want. The board is identical in every episode,
# so the town's shop draw is the game's dominant random variable -- and it is
# the one thing the tape does not read.
#
# MILK is bought by three of the eight shops. The draw decides whether milk
# settles near its $160 base or at the price floor: across the sampled games the
# mean late-game milk price was $79.5 when the town had drawn >=3 milk shops and
# $17.3 when it had drawn <=3, bottoming at $2.90. All seven of submission 14's
# league losses came in games with <=3 milk shops; with >=5 it went 4/4.
#
# The whole ~$3,200 dairy commitment is spent by day 7, but at day 6 the town has
# revealed 0 or 1 milk shops in 15 of 19 games. The tape is therefore making an
# unhedged bet and has no way to fold it.
#
# This is the fold. It is deliberately narrow: a cow is NOT just a milk engine,
# it is also a fertilizer engine (~380 COLLECT_FERTILIZER actions a game against
# only 61 FERTILIZE -- most of that fertilizer is sold, not used). A cow whose
# milk is worthless still returns roughly one fertilizer a day against one wheat
# of feed, so the loss being cut here is thin, and the gate only opens when milk
# demand is genuinely absent rather than merely weak.
MILK_SHOPS = ("PIZZA_SHOP", "ICE_CREAM_SHOP", "SMOOTHIE_SHOP")

# MEASURED, AND SHIPPING SWITCHED OFF. The reasoning above is sound and the
# correlation is real; the intervention is still wrong, for two reasons the A/B
# found and the analysis did not anticipate.
#
# 1. A cow is a fertilizer engine, not a milk engine. On seed 1030 -- zero milk
#    shops for the entire 30 days, the cleanest possible test -- folding the herd
#    at day 12 *lost* $9,297. One fertilizer a day against one wheat of feed pays
#    for the cow on its own, so there is no stranded capital to recover even when
#    milk is literally unsellable.
#
# 2. The signal is not readable when it would still be actionable. Shops unlock
#    one every three days to a cap of eight, so at day 12 only four have been
#    drawn and draws are i.i.d. -- seeing no milk shop yet says nothing about the
#    four still to come. Folding on that reading wrecked seeds that went on to
#    draw milk shops later: -$36,029 (1010), -$36,402 (5600), -$52,103 (6100).
#
# Waiting until the draw is complete inverts the sign but leaves nothing worth
# banking: `start=576, max_shops=0` scores +$1,259 on the one seed in fourteen
# where it fires and exactly $0 on every other, because by day 24 there are only
# six days of feed left to save. `stop_buy` is a pure no-op at any start after
# day 7 -- the route has bought all eight cows by then and never buys another.
#
# 28-seed paired A/B vs submission 14, both seats:
#
#   start=288 max_shops=1  (as reasoned)   0/28 seeds won   mean -$8,563
#   start=504 max_shops=1                  1/8  low-milk    mean    -$57
#   start=576 max_shops=0                  1/8  low-milk    mean   +$157
#
# Kept in the tree switched off because the town-draw finding it came from is
# what matters: the route is a fixed tape and the shop draw is the game's
# dominant random variable, worth $67k to $143k of final money. Folding the
# dairy line is simply not the lever that reads it.
DAIRY = {
    "on": False,
    "start": 576,       # day 24: the eighth and last shop has been drawn
    "max_shops": 0,     # and milk turned out to have no buyer at all
    "stop_feed": True,  # let the gated cows go rather than pay wheat to hold them
    "stop_buy": False,  # no-op after day 7: the route has already bought its herd
}


def _milk_demand(observation):
    town = observation.get("town") or {}
    shops = town.get("unlocked_shops") or []
    return sum(1 for shop in shops if shop in MILK_SHOPS)


def _dairy_gated(observation):
    if not DAIRY["on"]:
        return False
    if int(observation["step"]) < int(DAIRY["start"]):
        return False
    return _milk_demand(observation) <= int(DAIRY["max_shops"])


def _fold_dairy(action, observation):
    """Stop paying wheat to hold cows the town has no use for.

    FEED costs one WHEAT and one action turn per animal per day. Suppressing it
    on cow tiles lets those cows leave after two unfed days, which frees the
    wheat for sale. Sheep and geese are untouched: WOOL and EGG have their own
    buyers and are not part of this bet.
    """
    player = int(observation.get("player", 0))
    farms = observation.get("farms") or []
    if player >= len(farms):
        return
    farm = farms[player] or {}
    tiles = farm.get("tiles") or []

    def holds_cow(position):
        try:
            x, y = int(position[0]), int(position[1])
            tile = tiles[y][x]
        except (TypeError, ValueError, IndexError):
            return False
        return isinstance(tile, dict) and tile.get("animal") == "COW"

    if DAIRY["stop_feed"]:
        farmer = action.get("farmer")
        if farmer and farmer[0] == "FEED" and holds_cow(farm.get("farmer")):
            action["farmer"] = ["PASS"]
        hands = action.get("hands")
        positions = farm.get("hands") or []
        if isinstance(hands, list):
            for index, command in enumerate(hands):
                if (command and command[0] == "FEED"
                        and index < len(positions)
                        and holds_cow(positions[index])):
                    hands[index] = ["PASS"]

    if DAIRY["stop_buy"]:
        orders = action.get("market")
        if isinstance(orders, list):
            action["market"] = [order for order in orders
                                if not (len(order) >= 2
                                        and order[0] == "BUY_ANIMAL"
                                        and order[1] == "COW")]


def _dairy_env_overrides():
    import os
    if "KG_DAIRY" in os.environ:
        DAIRY["on"] = os.environ["KG_DAIRY"] == "1"
    for key, var in (("stop_feed", "KG_DAIRY_FEED"), ("stop_buy", "KG_DAIRY_BUY")):
        if var in os.environ:
            DAIRY[key] = os.environ[var] == "1"
    for key, var in (("start", "KG_DAIRY_START"), ("max_shops", "KG_DAIRY_SHOPS")):
        if var in os.environ:
            try:
                DAIRY[key] = int(float(os.environ[var]))
            except ValueError:
                pass


_dairy_env_overrides()


def agent(observation, configuration=None):
    action = _CORE_AGENT(observation, configuration)
    try:
        before = copy.deepcopy(action.get("market"))
    except Exception:
        return action
    try:
        # Fold first: dropping a cow purchase also frees the market slot it was
        # holding, which the overlay below can then fill with a sell.
        if _dairy_gated(observation):
            _fold_dairy(action, observation)
    except Exception:
        try:
            action["market"] = copy.deepcopy(before)
        except Exception:
            pass
    try:
        _apply(action, observation)
        action["market"] = action["market"][:MAX_ORDERS]
    except Exception:
        # The overlay is an optimisation, never a dependency: hand back exactly
        # what the chassis asked for.
        try:
            action["market"] = before
        except Exception:
            pass
    try:
        # Record what we actually issued, so next step's flow estimate can
        # subtract our own contribution to the inventory change.
        _brain(int(observation.get("player", 0)), int(observation["step"]))[1] \
            .note_own_sales(action.get("market"))
    except Exception:
        pass
    return action


agent.telemetry = getattr(_CORE_AGENT, "telemetry", None)
agent.core = core
agent.brains = _BRAINS
