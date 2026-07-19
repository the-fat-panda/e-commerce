"""Tests for date, id and validation helpers."""

from datetime import date

import pytest

from mercato.errors import ValidationError
from mercato.utils.dates import (
    add_business_days,
    business_days_between,
    is_business_day,
)
from mercato.utils.ids import new_id, slugify
from mercato.utils.validation import (
    is_valid_email,
    normalize_email,
    require_positive,
    require_non_empty,
)


# -- dates ---------------------------------------------------------------
def test_is_business_day():
    assert is_business_day(date(2026, 1, 5))   # Monday
    assert not is_business_day(date(2026, 1, 3))  # Saturday


def test_add_business_days_skips_weekend():
    friday = date(2026, 1, 2)
    assert add_business_days(friday, 1) == date(2026, 1, 5)  # Monday


def test_add_business_days_zero():
    d = date(2026, 1, 7)
    assert add_business_days(d, 0) == d


def test_business_days_between():
    # Monday -> next Monday is 5 business days
    assert business_days_between(date(2026, 1, 5), date(2026, 1, 12)) == 5


def test_add_business_days_negative_rejected():
    with pytest.raises(ValueError):
        add_business_days(date(2026, 1, 5), -1)


# -- ids -----------------------------------------------------------------
def test_new_id_is_unique():
    ids = {new_id() for _ in range(1000)}
    assert len(ids) == 1000


def test_new_id_prefix():
    assert new_id("order").startswith("order_")


def test_slugify():
    assert slugify("Hello, World!") == "hello-world"
    assert slugify("  Multiple   Spaces  ") == "multiple-spaces"


# -- validation ----------------------------------------------------------
def test_email_validation():
    assert is_valid_email("a@b.com")
    assert not is_valid_email("nope")
    assert normalize_email("  A@B.COM ") == "a@b.com"


def test_require_positive():
    require_positive(1, "x")
    with pytest.raises(ValidationError):
        require_positive(0, "x")


def test_require_non_empty():
    require_non_empty([1], "x")
    with pytest.raises(ValidationError):
        require_non_empty([], "x")
