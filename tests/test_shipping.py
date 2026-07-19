"""Tests for shipping quotes and delivery estimates (supported zones)."""

from datetime import date

import pytest

from mercato.money import Money
from mercato.shipping.models import ShippingMethod
from mercato.shipping.service import ShippingService
from mercato.utils.dates import is_business_day


@pytest.fixture
def shipping():
    return ShippingService()


def test_domestic_light_standard(shipping):
    quote = shipping.quote("US", 300, ShippingMethod.STANDARD)
    assert quote.zone == "domestic"
    assert quote.cost == Money(599, "USD")
    assert quote.transit_days == 5


def test_weight_tiers_add_cost(shipping):
    # 600g = one tier over the first 500g -> base + one per-tier charge.
    quote = shipping.quote("US", 600, ShippingMethod.STANDARD)
    assert quote.cost == Money(599 + 150, "USD")


def test_two_weight_tiers(shipping):
    # 1200g -> ceil((1200-500)/500) = 2 extra tiers
    quote = shipping.quote("US", 1200, ShippingMethod.STANDARD)
    assert quote.cost == Money(599 + 300, "USD")


def test_express_surcharge(shipping):
    quote = shipping.quote("US", 300, ShippingMethod.EXPRESS)
    assert quote.cost == Money(599 + 900, "USD")
    assert quote.transit_days == 2


def test_international_zone(shipping):
    quote = shipping.quote("GB", 300, ShippingMethod.STANDARD)
    assert quote.zone == "zone2"
    assert quote.cost == Money(1999, "USD")


def test_canada_zone(shipping):
    quote = shipping.quote("CA", 300, ShippingMethod.STANDARD)
    assert quote.zone == "zone1"


def test_estimate_delivery_is_future_business_day(shipping):
    eta = shipping.estimate_delivery("US", ShippingMethod.STANDARD,
                                     ship_from=date(2026, 1, 5))  # a Monday
    assert isinstance(eta, date)
    assert eta > date(2026, 1, 5)
    assert is_business_day(eta)


def test_options_cover_all_methods(shipping):
    options = list(shipping.options("US", 300))
    assert len(options) == 3
    methods = {o.method for o in options}
    assert methods == set(ShippingMethod)


def test_free_shipping_threshold(shipping):
    assert shipping.qualifies_for_free_shipping(Money.of("75"))
    assert not shipping.qualifies_for_free_shipping(Money.of("74.99"))
