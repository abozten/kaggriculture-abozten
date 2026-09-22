"""Sub42 market-only shadow layer (v4, current).

The economic layer below (sub40c copy, LITE_MODE) compiles the market queue
while farmer/hands pass through byte-identical to the parent action.

Dead ends recorded here so they are not retried without new evidence:
  * v1 worker graft (coop-fill): probe-proven harmful (escapes). Never touch
    worker inventories against a tape-routed chassis.
  * Premium sale floors: withholding structurally-crashed premiums strands
    them into the terminal floor dump (-2060 on tapes).
  * v3 route 9 -> 101 override + herd lock: -7,390 on mtmr_s1 (crop-plan
    mismatch dominates), +977 on Grim. No route swaps on end-state features.
"""

# DEV_BASE_BRIDGE_BEGIN
from . import sub40c as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith("__")})
# DEV_BASE_BRIDGE_END

_SUB40C_PARENT = agent
del agent

DEBUG = False

_SUB42_REPORT = {
    'lite_games': 0,
}


def agent(observation, configuration=None):
    result = _SUB40C_PARENT(observation, configuration)
    return result


agent.telemetry = _refresh_telemetry()
agent.telemetry["_SUB42_REPORT"] = _SUB42_REPORT
