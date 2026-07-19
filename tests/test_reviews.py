"""Tests for the reviews service."""

import pytest

from mercato.errors import ValidationError
from mercato.reviews.service import ReviewService


@pytest.fixture
def reviews():
    return ReviewService()


def test_add_and_list(reviews):
    reviews.add_review("prod-1", "user-1", 5, title="Great")
    reviews.add_review("prod-1", "user-2", 4)
    page = reviews.list_for_product("prod-1")
    assert page.total == 2


def test_rating_out_of_range_rejected(reviews):
    with pytest.raises(ValidationError):
        reviews.add_review("prod-1", "user-1", 6)
    with pytest.raises(ValidationError):
        reviews.add_review("prod-1", "user-1", 0)


def test_summary_average(reviews):
    reviews.add_review("prod-1", "u1", 5)
    reviews.add_review("prod-1", "u2", 4)
    reviews.add_review("prod-1", "u3", 3)
    summary = reviews.summary("prod-1")
    assert summary.count == 3
    assert summary.average == 4.0
    assert summary.histogram[5] == 1
    assert summary.histogram[1] == 0


def test_summary_with_no_reviews_is_safe(reviews):
    summary = reviews.summary("unknown-product")
    assert summary.count == 0
    assert summary.average == 0.0
    assert not summary.has_reviews


def test_top_rated_orders_by_average(reviews):
    reviews.add_review("a", "u1", 5)
    reviews.add_review("a", "u2", 5)
    reviews.add_review("b", "u1", 3)
    ranked = reviews.top_rated(["a", "b"])
    assert [s.product_id for s in ranked] == ["a", "b"]


def test_top_rated_respects_minimum_reviews(reviews):
    reviews.add_review("a", "u1", 5)
    ranked = reviews.top_rated(["a", "b"], minimum_reviews=1)
    assert [s.product_id for s in ranked] == ["a"]
