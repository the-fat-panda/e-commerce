"""Tests for the simulated payment gateway and service."""

import pytest

from mercato.errors import PaymentError, ValidationError
from mercato.money import Money
from mercato.payments.models import PaymentStatus
from mercato.payments.service import PaymentService


@pytest.fixture
def payments():
    return PaymentService()


def test_successful_charge(payments):
    payment = payments.charge("order_1", Money.of("50"), "4111111111111234")
    assert payment.status == PaymentStatus.CAPTURED
    assert payment.last4 == "1234"
    assert payment.amount == Money.of("50")


def test_declined_card(payments):
    with pytest.raises(PaymentError) as exc:
        payments.charge("order_1", Money.of("50"), "4111111111110000")
    assert exc.value.decline_code == "card_declined"


def test_insufficient_funds(payments):
    with pytest.raises(PaymentError) as exc:
        payments.charge("order_1", Money.of("50"), "4111111111110127")
    assert exc.value.decline_code == "insufficient_funds"


def test_full_refund(payments):
    payment = payments.charge("order_1", Money.of("50"), "4111111111111234")
    payments.refund(payment.id)
    assert payment.status == PaymentStatus.REFUNDED
    assert payment.net_captured.is_zero()


def test_partial_refund(payments):
    payment = payments.charge("order_1", Money.of("50"), "4111111111111234")
    payments.refund(payment.id, Money.of("20"))
    assert payment.status == PaymentStatus.PARTIALLY_REFUNDED
    assert payment.net_captured == Money.of("30")


def test_over_refund_rejected(payments):
    payment = payments.charge("order_1", Money.of("50"), "4111111111111234")
    with pytest.raises(ValidationError):
        payments.refund(payment.id, Money.of("60"))


def test_find_for_order(payments):
    payment = payments.charge("order_42", Money.of("10"), "4111111111111234")
    assert payments.find_for_order("order_42").id == payment.id
    assert payments.find_for_order("order_999") is None
