"""Offset-based pagination.

The catalog, order history and admin listings all page through potentially long
sequences the same way, so the slicing logic lives here once. ``paginate`` takes
an already-materialised sequence and returns a :class:`Page` describing one
window into it, including the metadata a UI needs to render pager controls
(total item count, total page count, and whether next/previous pages exist).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, List, Sequence, TypeVar

from mercato.errors import ValidationError

T = TypeVar("T")

DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100


@dataclass(frozen=True)
class Page(Generic[T]):
    """One window into a larger result set."""

    items: List[T]
    page: int
    per_page: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool

    @property
    def is_empty(self) -> bool:
        return len(self.items) == 0


def paginate(seq: Sequence[T], page: int = 1,
             per_page: int = DEFAULT_PER_PAGE) -> Page[T]:
    """Return the *page*-th window of *per_page* items from *seq*.

    Pages are 1-indexed. Requesting a page past the end yields an empty window
    rather than an error, which keeps callers simple when a result set shrinks
    between requests.
    """
    if page < 1:
        raise ValidationError("page must be >= 1", field="page")
    if per_page < 1:
        raise ValidationError("per_page must be >= 1", field="per_page")
    if per_page > MAX_PER_PAGE:
        per_page = MAX_PER_PAGE

    total = len(seq)
    start = (page - 1) * per_page
    end = start + per_page
    window = list(seq[start:end])

    total_pages = total // per_page
    has_prev = page > 1
    has_next = page < total_pages

    return Page(
        items=window,
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages,
        has_next=has_next,
        has_prev=has_prev,
    )
