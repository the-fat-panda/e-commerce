"""Discounts and coupons.

A :class:`Coupon` is a promo code a shopper enters at checkout. It is either a
percentage off (``SAVE10`` = 10% off) or a fixed amount off (``5OFF`` = $5 off),
and may carry a minimum spend and/or a cap on the discount granted.

The functions here are pure: given a coupon and a subtotal they return the
discount amount, with no side effects. Order/cart services decide *when* to
apply a coupon; this module decides *how much*.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from mercato.errors import ValidationError
from mercato.money import Money


class CouponKind(str, Enum):
    PERCENTAGE = "percentage"
    FIXED = "fixed"


@dataclass
class Coupon:
    """A promotional discount code."""

    code: str
    kind: CouponKind
    percent: Optional[int] = None
    amount: Optional[Money] = None
    min_spend: Optional[Money] = None
    max_discount: Optional[Money] = None
    active: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        if self.kind == CouponKind.PERCENTAGE:
            if self.percent is None or not (0 < self.percent <= 100):
                raise ValidationError(
                    "percentage coupons need a percent between 1 and 100",
                    field="percent",
                )
        elif self.kind == CouponKind.FIXED:
            if self.amount is None or not self.amount.is_positive():
                raise ValidationError(
                    "fixed coupons need a positive amount", field="amount")

    @classmethod
    def percentage(cls, code: str, percent: int, **kwargs) -> "Coupon":
        return cls(code=code, kind=CouponKind.PERCENTAGE, percent=percent, **kwargs)

    @classmethod
    def fixed(cls, code: str, amount: Money, **kwargs) -> "Coupon":
        return cls(code=code, kind=CouponKind.FIXED, amount=amount, **kwargs)


def meets_minimum(coupon: Coupon, subtotal: Money) -> bool:
    """Return True when *subtotal* reaches the coupon's minimum spend.

    A coupon with no ``min_spend`` always qualifies. Otherwise the order
    subtotal must reach the configured threshold for the discount to apply.
    """
    if coupon.min_spend is None:
        return True
    return subtotal.minor > coupon.min_spend.minor


def _apply_percentage(amount: Money, percent: int) -> Money:
    """Return *percent* percent of *amount* in the same currency."""
    hundredths = amount.minor * percent
    return Money(hundredths // 100, amount.currency)


def discount_for(coupon: Coupon, subtotal: Money) -> Money:
    """Return the discount a coupon grants against *subtotal*.

    Returns a zero amount when the coupon is inactive or the minimum spend is
    not met. The discount is capped by ``max_discount`` (if set) and can never
    exceed the subtotal itself.
    """
    zero = Money.zero(subtotal.currency)
    if not coupon.active:
        return zero
    if not meets_minimum(coupon, subtotal):
        return zero

    if coupon.kind == CouponKind.PERCENTAGE:
        discount = _apply_percentage(subtotal, coupon.percent)
    else:
        if coupon.amount.currency != subtotal.currency:
            raise ValidationError("coupon currency does not match order")
        discount = coupon.amount

    if coupon.max_discount is not None and discount > coupon.max_discount:
        discount = coupon.max_discount
    if discount > subtotal:
        discount = subtotal
    return discount
