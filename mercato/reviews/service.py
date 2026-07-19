"""Review service: submit reviews and compute rating aggregates."""

from __future__ import annotations

from typing import Dict, List, Optional

from mercato.errors import NotFoundError, ValidationError
from mercato.reviews.models import RatingSummary, Review
from mercato.utils.ids import new_id
from mercato.utils.pagination import Page, paginate

MIN_RATING = 1
MAX_RATING = 5


class ReviewService:
    """Stores reviews and derives per-product rating summaries."""

    def __init__(self) -> None:
        self._reviews: Dict[str, Review] = {}
        self._by_product: Dict[str, List[str]] = {}

    def add_review(
        self,
        product_id: str,
        user_id: str,
        rating: int,
        *,
        title: str = "",
        body: str = "",
        verified_purchase: bool = False,
    ) -> Review:
        if not (MIN_RATING <= rating <= MAX_RATING):
            raise ValidationError(
                f"rating must be between {MIN_RATING} and {MAX_RATING}",
                field="rating",
            )
        review = Review(
            id=new_id("rev"),
            product_id=product_id,
            user_id=user_id,
            rating=rating,
            title=title.strip(),
            body=body.strip(),
            verified_purchase=verified_purchase,
        )
        self._reviews[review.id] = review
        self._by_product.setdefault(product_id, []).append(review.id)
        return review

    def get(self, review_id: str) -> Review:
        review = self._reviews.get(review_id)
        if review is None:
            raise NotFoundError(f"Review {review_id} not found")
        return review

    def _reviews_for(self, product_id: str) -> List[Review]:
        ids = self._by_product.get(product_id, [])
        return [self._reviews[i] for i in ids]

    def list_for_product(self, product_id: str, *, page: int = 1,
                        per_page: int = 20) -> Page[Review]:
        reviews = self._reviews_for(product_id)
        reviews.sort(key=lambda r: r.created_at, reverse=True)
        return paginate(reviews, page=page, per_page=per_page)

    def summary(self, product_id: str) -> RatingSummary:
        """Return the aggregate rating summary for a product.

        A product with no reviews yields a zero count and an average of 0.0,
        never a division error.
        """
        reviews = self._reviews_for(product_id)
        histogram = {star: 0 for star in range(MIN_RATING, MAX_RATING + 1)}
        for review in reviews:
            histogram[review.rating] += 1

        count = len(reviews)
        if count == 0:
            average = 0.0
        else:
            total = sum(review.rating for review in reviews)
            average = round(total / count, 2)

        return RatingSummary(
            product_id=product_id,
            count=count,
            average=average,
            histogram=histogram,
        )

    def top_rated(self, product_ids: List[str], *,
                  minimum_reviews: int = 1) -> List[RatingSummary]:
        """Return summaries for the given products, best average first."""
        summaries = [self.summary(pid) for pid in product_ids]
        eligible = [s for s in summaries if s.count >= minimum_reviews]
        eligible.sort(key=lambda s: s.average, reverse=True)
        return eligible
