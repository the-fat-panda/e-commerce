"""Tests for discounts, tax and the pricing engine."""

from decimal import Decimal

import pytest

from mercato.money import Money
from mercato.pricing.discounts import Coupon, CouponKind, discount_for, meets_minimum
from mercato.pricing.engine import PricingEngine, PricingLine
from mercato.pricing.tax import TaxPolicy


# -- discounts -----------------------------------------------------------
def test_percentage_discount_round_number():
    coupon = Coupon.percentage("SAVE10", 10)
    assert discount_for(coupon, Money.of("100")) == Money.of("10")


def test_percentage_discount_twenty():
    coupon = Coupon.percentage("SAVE20", 20)
    assert discount_for(coupon, Money.of("50")) == Money.of("10")


def test_fixed_discount():
    coupon = Coupon.fixed("FIVE", Money.of("5"))
    assert discount_for(coupon, Money.of("40")) == Money.of("5")


def test_minimum_spend_above_threshold_qualifies():
    coupon = Coupon.percentage("WELCOME", 10, min_spend=Money.of("40"))
    # A subtotal comfortably above the minimum qualifies.
    assert meets_minimum(coupon, Money.of("60"))
    assert discount_for(coupon, Money.of("60")) == Money.of("6")


def test_minimum_spend_below_threshold_declined():
    coupon = Coupon.percentage("WELCOME", 10, min_spend=Money.of("40"))
    assert not meets_minimum(coupon, Money.of("30"))
    assert discount_for(coupon, Money.of("30")).is_zero()


def test_no_minimum_always_qualifies():
    coupon = Coupon.percentage("ANY", 10)
    assert meets_minimum(coupon, Money.of("1"))


def test_max_discount_caps():
    coupon = Coupon.percentage("BIG", 50, max_discount=Money.of("20"))
    assert discount_for(coupon, Money.of("100")) == Money.of("20")


def test_discount_never_exceeds_subtotal():
    coupon = Coupon.fixed("HUGE", Money.of("50"))
    assert discount_for(coupon, Money.of("30")) == Money.of("30")


def test_inactive_coupon_gives_nothing():
    coupon = Coupon.percentage("OLD", 10, active=False)
    assert discount_for(coupon, Money.of("100")).is_zero()


def test_bad_percentage_rejected():
    with pytest.raises(Exception):
        Coupon.percentage("BAD", 150)


# -- tax -----------------------------------------------------------------
def test_default_tax_rate():
    policy = TaxPolicy(default_rate=Decimal("0.10"))
    assert policy.tax_on(Money.of("100")) == Money.of("10")


def test_region_rate_overrides_default():
    policy = TaxPolicy(default_rate=Decimal("0.05"),
                       region_rates={"CA": Decimal("0.0725")})
    assert policy.tax_on(Money.of("200"), region="CA") == Money.of("14.50")


def test_category_override_wins():
    policy = TaxPolicy(default_rate=Decimal("0.10"),
                       category_overrides={"books": Decimal("0")})
    assert policy.tax_on(Money.of("50"), region="CA", category="books").is_zero()


def test_zero_rate_returns_zero():
    policy = TaxPolicy(default_rate=Decimal("0"))
    assert policy.tax_on(Money.of("99")).is_zero()


# -- engine --------------------------------------------------------------
def _lines():
    return [
        PricingLine("A", "Item A", Money.of("40"), 1),
        PricingLine("B", "Item B", Money.of("30"), 2),
    ]


def test_quote_subtotal_and_tax_without_coupon():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0.10")))
    quote = engine.quote(_lines())
    assert quote.subtotal == Money.of("100")
    assert quote.discount.is_zero()
    assert quote.tax == Money.of("10")
    assert quote.total == Money.of("110")


def test_quote_with_coupon_no_tax():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    coupon = Coupon.percentage("SAVE10", 10)
    quote = engine.quote(_lines(), coupon=coupon)
    assert quote.subtotal == Money.of("100")
    assert quote.discount == Money.of("10")
    assert quote.total == Money.of("90")


def test_quote_with_shipping():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    quote = engine.quote(_lines(), shipping=Money.of("7.50"))
    assert quote.total == Money.of("107.50")


def test_summarize_reports_savings():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    coupon = Coupon.percentage("SAVE25", 25)
    summary = engine.summarize(engine.quote(_lines(), coupon=coupon))
    assert summary["you_saved"] == "25%"
    assert summary["total"] == "$75.00"


# -- settlement ----------------------------------------------------------
def test_settle_without_store_credit():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0.10")))
    settlement = engine.settle(_lines(), shipping=Money.of("10"))
    # $100 subtotal, 10% tax, $10 shipping, no credit.
    assert settlement.subtotal == Money.of("100")
    assert settlement.tax == Money.of("10")
    assert settlement.credit_applied.is_zero()
    assert settlement.amount_due == Money.of("120")


def test_settle_credit_with_no_tax():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    settlement = engine.settle(
        _lines(), shipping=Money.of("10"), store_credit=Money.of("40"))
    # $100 + $10 shipping - $40 credit, tax-free jurisdiction.
    assert settlement.credit_applied == Money.of("40")
    assert settlement.credit_remaining.is_zero()
    assert settlement.amount_due == Money.of("70")


def test_settle_credit_exceeds_total_is_capped():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    settlement = engine.settle(_lines(), store_credit=Money.of("500"))
    # $100 order, $500 credit -> nothing to pay, $400 credit left.
    assert settlement.amount_due.is_zero()
    assert settlement.credit_remaining == Money.of("400")


# -- free-shipping incentive ---------------------------------------------
def test_full_shipping_below_incentive_threshold():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    quote = engine.quote(
        [PricingLine("A", "Item A", Money.of("120"), 1)],
        shipping=Money.of("10"),
    )
    # $120 is below the first incentive tier -> full shipping fee.
    assert quote.shipping == Money.of("10")
    assert quote.total == Money.of("130")


def test_half_off_shipping_tier():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    quote = engine.quote(
        [PricingLine("A", "Item A", Money.of("200"), 1)],
        shipping=Money.of("10"),
    )
    # $200 discounted subtotal earns 50% off the $10 shipping fee.
    assert quote.shipping == Money.of("5")
    assert quote.total == Money.of("205")
