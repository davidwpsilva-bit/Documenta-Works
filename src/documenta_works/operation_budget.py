"""Per-call deadline shared by nested read-only operations, isolated across MCP workers."""

from contextlib import contextmanager
from contextvars import ContextVar
import time

_deadline = ContextVar("documenta_operation_deadline", default=None)


class BudgetExceeded(RuntimeError):
    pass


def check_budget():
    deadline = _deadline.get()
    if deadline is not None and time.monotonic() >= deadline:
        raise BudgetExceeded()


@contextmanager
def operation_budget(seconds):
    previous = _deadline.get()
    deadline = time.monotonic() + seconds
    token = _deadline.set(min(previous, deadline) if previous is not None else deadline)
    try:
        yield
    finally:
        _deadline.reset(token)
