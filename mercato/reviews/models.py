"""Review domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict

from mercato.utils.dates import utcnow


@dataclass
class Review:
    """A single customer product review (1–5 stars)."""

    id: str
    product_id: str
    user_id: str
    rating: int
    title: str = ""
    body: str = ""
    verified_purchase: bool = False
    created_at: datetime = field(default_factory=utcnow)


@dataclass(frozen=True)
class RatingSummary:
    """Aggregate rating information for a product."""

    product_id: str
    count: int
    average: float
    histogram: Dict[int, int]  # star -> number of reviews

    @property
    def has_reviews(self) -> bool:
        return self.count > 0
