"""Per-request best-effort budget. Does not interrupt blocking database calls."""
from contextlib import contextmanager
from contextvars import ContextVar
import math
import os
import time

_deadline = ContextVar("agent_deadline", default=None)


def remaining_seconds():
    deadline = _deadline.get()
    return math.inf if deadline is None else max(0.0, deadline - time.monotonic())


@contextmanager
def request_budget():
    try:
        seconds = float(os.getenv("AGENT_REQUEST_BUDGET_SECONDS", "38"))
    except ValueError:
        seconds = 38.0
    if not math.isfinite(seconds):
        seconds = 38.0
    token = _deadline.set(time.monotonic() + max(5.0, min(40.0, seconds)))
    try:
        yield
    finally:
        _deadline.reset(token)
