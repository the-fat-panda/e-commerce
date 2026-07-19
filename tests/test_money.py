"""Tests for the Money value type."""

import pytest

from mercato.money import Money, round_half_up, minor_units
from decimal import Decimal


def test_of_builds_from_major_units():
    assert Money.of("19.99").minor == 1999
    assert Money.of(20).minor == 2000
    assert Money.of("0.01").minor == 1


def test_zero_and_predicates():
    assert Money.zero().is_zero()
    assert not Money.zero().is_positive()
    assert Money.of("1").is_positive()


def test_addition_and_subtraction():
    assert Money.of("5") + Money.of("3") == Money.of("8")
    assert Money.of("5") - Money.of("3") == Money.of("2")


def test_multiplication_by_quantity():
    assert Money.of("4.50") * 3 == Money.of("13.50")
    assert 3 * Money.of("4.50") == Money.of("13.50")


def test_multiplication_requires_int():
    with pytest.raises(TypeError):
        Money.of("4.50") * 1.5


def test_scale_rounds_half_up():
    # 8% of $12.34 = $0.9872 -> rounds to $0.99
    assert Money(1234).scale("0.08") == Money(99)
    # exact
    assert Money.of("100").scale("0.1") == Money.of("10")


def test_allocate_distributes_remainder():
    parts = Money.of("10").allocate([1, 1, 1])
    assert sum(p.minor for p in parts) == 1000
    assert [p.minor for p in parts] == [334, 333, 333]


def test_allocate_by_weight():
    parts = Money.of("10").allocate([3, 1])
    assert [p.minor for p in parts] == [750, 250]


def test_currency_mismatch_raises():
    with pytest.raises(ValueError):
        Money(100, "USD") + Money(100, "EUR")


def test_comparisons():
    assert Money.of("5") > Money.of("4")
    assert Money.of("4") < Money.of("5")
    assert Money.of("5") >= Money.of("5")
    assert Money.of("5") <= Money.of("5")


def test_formatting():
    assert Money.of("19.99").format() == "$19.99"
    assert Money(500, "EUR").format() == "€5.00"
    assert Money(500, "JPY").format() == "¥500"


def test_round_half_up_helper():
    assert round_half_up(Decimal("2.5")) == 3
    assert round_half_up(Decimal("2.4")) == 2


def test_minor_units_lookup():
    assert minor_units("USD") == 100
    assert minor_units("JPY") == 1
    assert minor_units("ZZZ") == 100  # unknown defaults to 2dp
