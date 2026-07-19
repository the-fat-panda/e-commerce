"""Shared, dependency-free utilities used across Mercato services."""

from mercato.utils.ids import new_id, slugify
from mercato.utils.pagination import Page, paginate
from mercato.utils.validation import (
    require,
    require_non_empty,
    require_positive,
    is_valid_email,
    normalize_email,
)

__all__ = [
    "new_id",
    "slugify",
    "Page",
    "paginate",
    "require",
    "require_non_empty",
    "require_positive",
    "is_valid_email",
    "normalize_email",
]
