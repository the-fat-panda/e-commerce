"""Tests for offset pagination.

These use page sizes that divide the total evenly, the common case in the
listing endpoints that use this helper.
"""

import pytest

from mercato.errors import ValidationError
from mercato.utils.pagination import paginate


def test_first_page():
    page = paginate(list(range(40)), page=1, per_page=10)
    assert page.items == list(range(10))
    assert page.page == 1
    assert page.total == 40
    assert page.total_pages == 4
    assert page.has_next
    assert not page.has_prev


def test_middle_page():
    page = paginate(list(range(40)), page=2, per_page=10)
    assert page.items == list(range(10, 20))
    assert page.has_next
    assert page.has_prev


def test_last_page():
    page = paginate(list(range(40)), page=4, per_page=10)
    assert page.items == list(range(30, 40))
    assert not page.has_next
    assert page.has_prev


def test_page_past_end_is_empty():
    page = paginate(list(range(40)), page=5, per_page=10)
    assert page.items == []
    assert page.is_empty


def test_single_full_page():
    page = paginate(list(range(10)), page=1, per_page=10)
    assert page.total_pages == 1
    assert not page.has_next


def test_per_page_is_capped():
    page = paginate(list(range(10)), page=1, per_page=10_000)
    assert page.per_page == 100


def test_invalid_page():
    with pytest.raises(ValidationError):
        paginate([1, 2, 3], page=0)


def test_invalid_per_page():
    with pytest.raises(ValidationError):
        paginate([1, 2, 3], page=1, per_page=0)
