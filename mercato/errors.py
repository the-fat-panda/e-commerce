"""Exception hierarchy shared across Mercato services.

Every error raised deliberately by the domain layer derives from
:class:`MercatoError`, which makes it easy for an application boundary (an HTTP
handler, a CLI, a message consumer) to distinguish expected business errors
from genuinely unexpected failures.
"""

from __future__ import annotations

from typing import Optional


class MercatoError(Exception):
    """Base class for all domain errors.

    Attributes:
        message: Human readable description of the problem.
        code: A stable, machine readable slug an API layer can map to an
            error response. Defaults to a lower-snake version of the class
            name when not provided explicitly.
    """

    default_code = "mercato_error"

    def __init__(self, message: str, *, code: Optional[str] = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"{type(self).__name__}(code={self.code!r}, message={self.message!r})"


class NotFoundError(MercatoError):
    """Raised when an entity referenced by id does not exist."""

    default_code = "not_found"


class ValidationError(MercatoError):
    """Raised when caller supplied data fails a business rule."""

    default_code = "validation_error"

    def __init__(self, message: str, *, field: Optional[str] = None,
                 code: Optional[str] = None) -> None:
        super().__init__(message, code=code)
        self.field = field


class ConflictError(MercatoError):
    """Raised when an operation conflicts with current state.

    Typically used for illegal lifecycle transitions (e.g. paying an order
    that is already cancelled) or uniqueness violations.
    """

    default_code = "conflict"


class InsufficientStockError(MercatoError):
    """Raised when a stock operation cannot be satisfied."""

    default_code = "insufficient_stock"

    def __init__(self, sku: str, requested: int, available: int) -> None:
        message = (
            f"Insufficient stock for {sku}: requested {requested}, "
            f"available {available}"
        )
        super().__init__(message)
        self.sku = sku
        self.requested = requested
        self.available = available


class PaymentError(MercatoError):
    """Raised when a simulated payment authorization or capture fails."""

    default_code = "payment_error"

    def __init__(self, message: str, *, decline_code: Optional[str] = None) -> None:
        super().__init__(message)
        self.decline_code = decline_code
