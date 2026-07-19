"""Tests for user accounts, addresses and address formatting."""

import pytest

from mercato.errors import ConflictError, NotFoundError, ValidationError
from mercato.users.models import Address
from mercato.users.service import UserService, format_address


@pytest.fixture
def users():
    return UserService()


def test_register_and_get(users):
    user = users.register("a@example.com", "Ada Lovelace")
    assert users.get(user.id).name == "Ada Lovelace"
    assert user.email == "a@example.com"


def test_email_is_normalized(users):
    user = users.register("  Ada@Example.COM ", "Ada")
    assert user.email == "ada@example.com"


def test_duplicate_email_rejected(users):
    users.register("a@example.com", "Ada")
    with pytest.raises(ConflictError):
        users.register("A@example.com", "Ada Again")


def test_invalid_email_rejected(users):
    with pytest.raises(ValidationError):
        users.register("not-an-email", "Nobody")


def test_find_by_email(users):
    users.register("a@example.com", "Ada")
    assert users.find_by_email("a@example.com") is not None
    assert users.find_by_email("missing@example.com") is None


def test_add_address_and_default(users):
    user = users.register("a@example.com", "Ada")
    addr = users.add_address(
        user.id, line1="1 Main St", city="Anytown",
        state="CA", postal_code="90001", country="US", make_default=True)
    assert user.default_address().id == addr.id


def test_first_address_becomes_default(users):
    user = users.register("a@example.com", "Ada")
    addr = users.add_address(
        user.id, line1="1 Main St", city="Anytown",
        state="CA", postal_code="90001", country="US")
    assert user.default_address_id == addr.id


def test_unknown_user_raises(users):
    with pytest.raises(NotFoundError):
        users.get("user_missing")


def test_format_address_full_us():
    addr = Address(
        id="a", line1="1 Main St", line2="Suite 200", city="Anytown",
        state="CA", postal_code="90001", country="US")
    label = format_address(addr)
    assert "1 Main St" in label
    assert "Suite 200" in label
    assert "Anytown CA 90001" in label
    assert label.endswith("US")
