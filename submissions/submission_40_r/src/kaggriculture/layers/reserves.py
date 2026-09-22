"""Submission 40 current layer: reserves."""
from .bootstrap import _PUMP_ROOM

# KAGGLE_BODY_START
def _get_cash_reserve(step):
    if step < 260:
        return 500
    elif step < 600:
        return 350
    else:
        return 150


def _get_shed_reserve(step):
    if (240 <= step <= 270) or (480 <= step <= 510):
        return 30
    return _PUMP_ROOM


