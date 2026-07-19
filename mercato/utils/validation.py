"""Small validation helpers that raise :class:`ValidationError` on failure.

These keep service code readable — a single ``require_positive(qty, "quantity")``
reads better than an inline ``if`` with a hand-written message, and guarantees a
consistent error shape across the whole codebase.
"""

from __future__ import annotations

import re
from typing import Optional, Sized

from mercato.errors import ValidationError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def require(condition: bool, message: str, *, field: Optional[str] = None) -> None:
    """Raise :class:`ValidationError` when *condition* is falsy."""
    if not condition:
        raise ValidationError(message, field=field)


def require_non_empty(value: Optional[Sized], field: str) -> None:
    """Require that *value* is present and non-empty."""
    if value is None or len(value) == 0:
        raise ValidationError(f"{field} must not be empty", field=field)


def require_positive(value: int, field: str) -> None:
    """Require that *value* is a strictly positive integer."""
    if value is None or value <= 0:
        raise ValidationError(f"{field} must be a positive number", field=field)


def is_valid_email(email: str) -> bool:
    """Return True when *email* looks structurally like an address."""
    if not email:
        return False
    return bool(_EMAIL_RE.match(email.strip()))


def normalize_email(email: str) -> str:
    """Lowercase and trim an email for consistent storage and lookup."""
    if not is_valid_email(email):
        raise ValidationError("A valid email address is required", field="email")
    return email.strip().lower()
