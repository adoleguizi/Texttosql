"""Context variable helpers for request-scoped logging."""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any

_LOG_CONTEXT: ContextVar[dict[str, Any] | None] = ContextVar(
    "texttosql_log_context",
    default=None,
)


def get_log_context() -> dict[str, Any]:
    """Return the current request-scoped log context."""
    current = _LOG_CONTEXT.get()
    return {} if current is None else dict(current)


def set_log_context(context: dict[str, Any]) -> Token[dict[str, Any] | None]:
    """Replace the current log context."""
    return _LOG_CONTEXT.set(dict(context))


def bind_log_context(**kwargs: Any) -> Token[dict[str, Any] | None]:
    """Merge non-null values into the current context and return a reset token."""
    current = get_log_context()
    clean_values = {key: value for key, value in kwargs.items() if value is not None}
    current.update(clean_values)
    return _LOG_CONTEXT.set(current)


def clear_log_context() -> None:
    """Clear the current request-scoped log context."""
    _LOG_CONTEXT.set({})


def reset_log_context(token: Token[dict[str, Any] | None]) -> None:
    """Reset the context state to a previous token."""
    _LOG_CONTEXT.reset(token)
