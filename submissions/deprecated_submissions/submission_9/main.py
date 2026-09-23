"""Submission 9 — the public v31 route chassis with a price-aware market overlay.

The chassis (`v31_core.py`) is Ahmed Berat Ozer's public Kaggriculture v31 agent,
vendored unmodified under Apache-2.0; see README.md for the attribution chain.

That chassis ships a `front_run` layer, but its factory call
`make_agent(_ROUTES, router=_router, **_SETTINGS)` never passes `opponent_plan`,
so the layer's `if cfg["front_run"] and self.opponent_plan:` guard is always
False and the layer never fires. This module fills that slot from the other
side: rather than needing the opponent's tape handed to it, it reads our own
route (both farms route off the same public shop draw, and every route converges
at step 648) and prices the result against the engine's own supply curve.

The chassis is not modified. This wrapper only appends SELL orders, in slots the
chassis left free, for stock the chassis has already decided to keep in the shed.
Any failure returns the chassis action untouched.
"""
import copy
import hashlib
import importlib.util
import sys
from pathlib import Path

_SIBLINGS = ("v31_core.py", "market_overlay.py")


def _agent_dir():
    """Locate this agent's own directory without relying on ``__file__``.

    The competition runner loads an agent with ``exec(compile(src), {})``, so
    ``__file__`` is simply not defined -- reading it raises NameError before the
    agent exists at all. ``co_filename`` carries the compiled path instead, but
    degrades to ``"<string>"`` when the runner compiles without one. So try each
    mechanism in turn and accept the first directory that actually holds the
    sibling modules, rather than trusting any one of them.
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


def _load_sibling(filename):
    """Import a sibling module by path, under a name derived from that path.

    Several copies of an agent can share `sys.path` in a tournament runner, so a
    plain module name could bind to another copy's file.
    """
    path = _HERE / filename
    tag = hashlib.sha256(str(path).encode()).hexdigest()[:12]
    alias = "_kg9_" + filename[:-3] + "_" + tag
    if alias in sys.modules:
        return sys.modules[alias]
    spec = importlib.util.spec_from_file_location(alias, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


core = _load_sibling("v31_core.py")
market_overlay = _load_sibling("market_overlay.py")

_CORE_AGENT = core.agent
MAX_ORDERS = getattr(core, "MAX_ORDERS", 10)
LAST_ACT_STEP = getattr(core, "LAST_ACT_STEP", 718)
_BRAINS = {}


def _brain(player, step):
    """One brain per player, reset when a fresh episode starts on this process."""
    state = _BRAINS.get(player)
    if state is None or step == 0 or step < state[0]:
        state = [step, market_overlay.MarketBrain()]
        _BRAINS[player] = state
    state[0] = step
    return state[1]


def _our_route(player):
    """The tape the chassis is currently replaying for this player, if known."""
    chassis = _CORE_AGENT.chassis if hasattr(_CORE_AGENT, "chassis") else core._IMPL.chassis
    state = chassis.players.get(player) or {}
    route = state.get("route")
    if route is None or route not in chassis.routes:
        return None
    return chassis.routes[route]


def _scheduled_supply(tape, step, window):
    """Units the readable schedule puts on the market over the next `window` steps.

    Both farms pick their route from the same public shop draw and all routes
    converge at step 648, so our own tape is a usable read on the opponent's
    imminent supply -- which is precisely what the chassis' dormant `front_run`
    layer wanted from `opponent_plan`.
    """
    supply = {}
    for t in range(step + 1, min(step + 1 + window, LAST_ACT_STEP + 1)):
        if not (0 <= t < len(tape)) or not isinstance(tape[t], dict):
            continue
        for order in tape[t].get("market") or []:
            if isinstance(order, list) and len(order) >= 3 and order[0] == "SELL":
                try:
                    units = int(order[2])
                except (TypeError, ValueError):
                    continue
                if units > 0:
                    supply[order[1]] = supply.get(order[1], 0) + units
    return supply


def _apply(action, observation):
    """Append price-aware sells into the chassis action's free market slots."""
    tune = market_overlay.TUNE
    step = int(observation["step"])
    if step > tune["last_step"]:
        return  # the terminal machinery owns the end of the episode
    orders = action.get("market")
    if not isinstance(orders, list):
        return
    free_slots = MAX_ORDERS - len(orders)
    if free_slots <= 0:
        return

    market = observation.get("market") or {}
    inventory = market.get("inventory") or {}
    prices = market.get("prices") or {}
    brain = _brain(int(observation.get("player", 0)), step)
    if not brain.check_calibration(inventory, prices):
        return

    view = core.FarmView(observation)
    projected = core.projected_shed(action, view)
    tape = _our_route(int(observation.get("player", 0)))
    pressure = _scheduled_supply(tape, step, int(tune["frontrun_window"])) if tape else {}
    brain.harvest(action, inventory, projected, free_slots, pressure)


def agent(observation, configuration=None):
    action = _CORE_AGENT(observation, configuration)
    try:
        before = copy.deepcopy(action.get("market"))
    except Exception:
        return action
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
    return action


agent.telemetry = getattr(_CORE_AGENT, "telemetry", None)
agent.core = core
agent.brains = _BRAINS
