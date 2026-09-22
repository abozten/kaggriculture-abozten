"""Sub42 route-selection override on top of the frozen Sub40C stack (v3).

Loss anatomy (ladder ep.112014364 vs mtmr_s1 gold 3032.7; ep.111868529;
ep.111820139 as non-yarn control):
  * shops[:2] = (YARN_STORE, BAKERY) -> _router -> _V92_TABLE -> route 9:
    6 cows + 11 sheep, 0 geese all game. Gold runs 6 sheep + 2 cows + 9 geese
    on the same board and wins by 22k.
  * Route 101 is route 9's goose-twin (static tape census): same 6 cows, same
    ~8k/8.2k/7.2k planned sale profile, 5 sheep -> 5 geese
    (12 pastures + 7 coops vs 17 + 2).

Method (single decision, chassis-native):
  * At the step-144 route adoption, when the parent picks route 9 on a board
    with egg demand (BAKERY+BRUNCH >= 1), rewrite the router latch
    (`players[p]['router_state']['route'] = 101`). The latch makes it sticky;
    every game already adopts its route at 144 (opening runs route 0), so a
    0->101 adoption is exactly as supported as the native 0->9.
  * Lock the `_v9_herd` latch (`decided`, species None) so the day-9+ herd
    wrapper cannot convert the geese back to sheep on high-wool boards.
  * Yield to the day-27 force (router sets route 2 at step 648): no writes at
    step >= 648.
  * v1 worker graft (coop-fill) was probe-proven harmful (bought goose rotted
    in inventories, 8 escapes) and is NOT retried; workers/market pass through
    untouched.

Validation: tape_eval on yarn route-9 losses + non-yarn control.
"""

# DEV_BASE_BRIDGE_BEGIN
from . import sub40c as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB40C_PARENT = agent
del agent

DEBUG = False

_ROUTE_FROM = 9
_ROUTE_TO = 101
_DECIDE_STEP = 144
_DAY27_STEP = 648

_SUB42_REPORT = {
    'route_overrides': 0,
    'herd_locks': 0,
    'override_games': 0,
}


def _sub42_route_override(obs):
    """Rewrite the router latch 9 -> 101 on egg-demand yarn boards. Idempotent."""
    try:
        step = int(obs["step"])
        if step < _DECIDE_STEP or step >= _DAY27_STEP:
            return
        seat = int(obs["player"])
        players = _IMPL.chassis.players
        st = players.get(seat)
        if not isinstance(st, dict):
            return
        if st.get("route") != _ROUTE_FROM:
            return
        if _ROUTE_TO not in _IMPL.chassis.routes:
            return
        shops = (obs.get("town") or {}).get("unlocked_shops", []) or []
        egg_shops = sum(s in ("BAKERY", "BRUNCH_SPOT") for s in shops)
        if egg_shops < 1:
            return
        rstate = st.get("router_state")
        if not isinstance(rstate, dict):
            return
        if rstate.get("route") == _ROUTE_TO:
            return
        rstate["route"] = _ROUTE_TO
        st["route"] = _ROUTE_TO
        _SUB42_REPORT["route_overrides"] += 1
        # Lock the herd wrapper: decided with no species -> geese stay geese.
        try:
            _V9_HERD[seat] = {"step": step, "decided": True, "species": None}
            _SUB42_REPORT["herd_locks"] += 1
        except Exception:
            pass
    except Exception:
        pass


def agent(observation, configuration=None):
    result = _SUB40C_PARENT(observation, configuration)
    try:
        _sub42_route_override(observation)
        return result
    except Exception:
        if DEBUG:
            raise
        return result


agent.telemetry = _refresh_telemetry()
agent.telemetry["_SUB42_REPORT"] = _SUB42_REPORT
