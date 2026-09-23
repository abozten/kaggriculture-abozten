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


# --- idle-turn salvage ----------------------------------------------------
#
# The route is a fixed tape and it runs out of things to say: across 12 league
# games it issued PASS on 427 worker-turns, roughly a fifth of every turn all
# three workers have. That on its own is the tape's business -- but 135 of those
# PASS turns were spent standing on a tile that had something to collect.
#
# Per game, PASS while standing on:
#
#     a harvestable plant            90.8
#     an animal with fertilizer      34.8
#     an animal holding product       9.2
#
# Only the animal cases are taken here, and the distinction is not caution for
# its own sake. Animal fertilizer regenerates every day and animal product is
# capped at `max_held`, so collecting either takes nothing the route was saving:
# the units are forfeited anyway if left. A standing *plant* is the opposite --
# for the one-time crops (wheat, carrot, melon) HARVEST ends the plant and
# forfeits every unit it had not grown yet, so harvesting one early because the
# tape happened to say PASS would be strictly destructive. That is 90 of the 135
# turns and it is deliberately left alone.
#
# Nothing the tape actually asked for is touched: only PASS is rewritten.
IDLE = {
    "on": True,
    "fertilizer": True,      # collect from an animal we already stand on
    "animal_harvest": True,  # take capped product from an animal we already stand on
}


def _salvage_idle(action, observation):
    """Give a PASSing worker something to collect from the tile it is on."""
    if not IDLE["on"]:
        return
    player = int(observation.get("player", 0))
    farms = observation.get("farms") or []
    if player >= len(farms):
        return
    farm = farms[player] or {}
    tiles = farm.get("tiles") or []

    def tile_at(position):
        try:
            x, y = int(position[0]), int(position[1])
            tile = tiles[y][x]
        except (TypeError, ValueError, IndexError):
            return None
        return tile if isinstance(tile, dict) else None

    def replacement(position):
        tile = tile_at(position)
        if tile is None or not tile.get("animal"):
            return None
        if IDLE["fertilizer"] and tile.get("fertilizer_available"):
            return ["COLLECT_FERTILIZER"]
        if IDLE["animal_harvest"]:
            try:
                held = int(tile.get("yield_units") or 0)
            except (TypeError, ValueError):
                held = 0
            if held > 0:
                return ["HARVEST"]
        return None

    farmer = action.get("farmer")
    if farmer and farmer[0] == "PASS":
        swap = replacement(farm.get("farmer"))
        if swap:
            action["farmer"] = swap

    hands = action.get("hands")
    positions = farm.get("hands") or []
    if isinstance(hands, list):
        for index, command in enumerate(hands):
            if command and command[0] == "PASS" and index < len(positions):
                swap = replacement(positions[index])
                if swap:
                    hands[index] = swap


def _idle_env_overrides():
    import os
    for key, var in (("on", "KG_IDLE"), ("fertilizer", "KG_IDLE_FERT"),
                     ("animal_harvest", "KG_IDLE_HARVEST")):
        if var in os.environ:
            IDLE[key] = os.environ[var] == "1"


_idle_env_overrides()


def agent(observation, configuration=None):
    action = _CORE_AGENT(observation, configuration)
    try:
        before = copy.deepcopy(action.get("market"))
    except Exception:
        return action
    try:
        _salvage_idle(action, observation)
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
