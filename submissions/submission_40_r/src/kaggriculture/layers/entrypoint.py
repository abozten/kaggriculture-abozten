"""Submission 40 current layer: entrypoint."""
from ..legacy import sub39_runtime as _base
globals().update({k: v for k, v in vars(_base).items() if not k.startswith('__')})
from .bootstrap import DEBUG, _SUB39_PARENT, _SUB40C_REPORT
from .state import _mpc_state
from .controller import _sub40_controller
from .season_policy import candidate_agent

# KAGGLE_BODY_START
# --- merged telemetry ---------------------------------------------------
# Each stitched layer exports only its own report on `agent.telemetry`, so the
# final export masked every parent counter: the legacy chain ends at
# `_ALT_REPORT`, and intermediate reports such as `_V44Y_REPORT` hang off
# their own wrappers. Capture live references to the module-level report
# dicts -- they are mutated in place and never rebound -- and nest them under
# their names inside this layer's exported report. This layer's counters stay
# flat on top (the exported object identity is unchanged, so import-time
# readers such as overlay_main keep working); parent layers become reachable
# as e.g. telemetry['_V44Y_REPORT']['v44y_reorder_turns'].
_PARENT_TELEMETRY = {
    _name: _value
    for _name, _value in globals().items()
    if _name.lower().endswith(("_report", "_stats"))
    and isinstance(_value, dict)
    and _value is not _SUB40C_REPORT
}
_SUB40C_TELEMETRY = _SUB40C_REPORT


def _refresh_telemetry():
    """Nest parent-layer report dicts into the exported telemetry (idempotent)."""
    for _name, _report in _PARENT_TELEMETRY.items():
        _SUB40C_TELEMETRY[_name] = _report
    if 'agent' in globals():
        globals()['agent'].telemetry = _SUB40C_TELEMETRY
    return _SUB40C_TELEMETRY


def legacy_agent(observation, configuration=None):
    st = _mpc_state(observation)
    result = _SUB39_PARENT(observation, configuration)
    try:
        return _sub40_controller(observation, result, st)
    except Exception:
        _SUB40C_REPORT['mpc_errors'] += 1
        if DEBUG:
            # Development aid: surface the traceback this handler masks.
            raise
        return result


USE_NEW_POLICY = False


def agent(observation, configuration=None):
    if USE_NEW_POLICY:
        return candidate_agent(observation, configuration)
    return legacy_agent(observation, configuration)


agent.telemetry = _refresh_telemetry()




