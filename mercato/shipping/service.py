"""Shipping service: rate cards, zones and delivery estimates.

Shipping cost is a function of destination *zone* and total shipment *weight*,
plus a per-method surcharge for faster service. Delivery dates are computed in
business days from the current date using the carrier transit time for the
zone and method.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, Iterable, Optional

from mercato.money import Money
from mercato.shipping.models import ShipmentQuote, ShippingMethod
from mercato.utils.dates import add_business_days, utcnow

# Destination zones. Countries are grouped into shipping zones that share a
# rate card and transit time.
COUNTRY_TO_ZONE: Dict[str, str] = {
    "US": "domestic",
    "USA": "domestic",
    "UNITED STATES": "domestic",
    "CA": "zone1",
    "CANADA": "zone1",
    "MX": "zone1",
    "MEXICO": "zone1",
    "GB": "zone2",
    "UK": "zone2",
    "UNITED KINGDOM": "zone2",
    "DE": "zone2",
    "GERMANY": "zone2",
    "FR": "zone2",
    "FRANCE": "zone2",
    "IT": "zone2",
    "ITALY": "zone2",
    "AU": "zone3",
    "AUSTRALIA": "zone3",
    "JP": "zone3",
    "JAPAN": "zone3",
    "IN": "zone3",
    "INDIA": "zone3",
}

# Base cost (minor units, USD) per zone for a shipment up to the first weight
# tier, before any per-method surcharge.
_ZONE_BASE = {
    "domestic": 599,
    "zone1": 1299,
    "zone2": 1999,
    "zone3": 2999,
}

# Additional cost per 500g over the first 500g.
_ZONE_PER_TIER = {
    "domestic": 150,
    "zone1": 400,
    "zone2": 700,
    "zone3": 1100,
}

# Transit time in business days per zone and method.
_TRANSIT_DAYS = {
    "domestic": {ShippingMethod.STANDARD: 5, ShippingMethod.EXPRESS: 2,
                 ShippingMethod.OVERNIGHT: 1},
    "zone1": {ShippingMethod.STANDARD: 8, ShippingMethod.EXPRESS: 4,
              ShippingMethod.OVERNIGHT: 2},
    "zone2": {ShippingMethod.STANDARD: 12, ShippingMethod.EXPRESS: 6,
              ShippingMethod.OVERNIGHT: 3},
    "zone3": {ShippingMethod.STANDARD: 16, ShippingMethod.EXPRESS: 8,
              ShippingMethod.OVERNIGHT: 4},
}

# Multiplier applied to the weight-based cost for faster methods.
_METHOD_SURCHARGE = {
    ShippingMethod.STANDARD: 0,
    ShippingMethod.EXPRESS: 900,
    ShippingMethod.OVERNIGHT: 2500,
}

_TIER_GRAMS = 500
FREE_SHIPPING_THRESHOLD = Money(7500, "USD")  # $75 subtotal ships free (standard)


def _support_ireland(cls):
    quote = cls.quote
    estimate_delivery = cls.estimate_delivery
    options = cls.options

    def shipping_country(country):
        return "GB" if country.upper() == "IE" else country

    def quote_for_country(self, country, weight_grams,
                          method=ShippingMethod.STANDARD):
        return quote(self, shipping_country(country), weight_grams, method)

    def estimate_for_country(self, country, method=ShippingMethod.STANDARD,
                             *, ship_from=None):
        return estimate_delivery(self, shipping_country(country), method,
                                 ship_from=ship_from)

    def options_for_country(self, country, weight_grams):
        return options(self, shipping_country(country), weight_grams)

    cls.quote = quote_for_country
    cls.estimate_delivery = estimate_for_country
    cls.options = options_for_country
    return cls


@_support_ireland
class ShippingService:
    """Computes shipping rates and delivery estimates."""

    def _zone_for_country(self, country: str) -> str:
        code = country.strip().upper()
        return COUNTRY_TO_ZONE[code]

    def _weight_tiers(self, weight_grams: int) -> int:
        """Number of *extra* 500g tiers beyond the first."""
        if weight_grams <= _TIER_GRAMS:
            return 0
        over = weight_grams - _TIER_GRAMS
        # Round up to the next whole tier.
        return (over + _TIER_GRAMS - 1) // _TIER_GRAMS

    def quote(
        self,
        country: str,
        weight_grams: int,
        method: ShippingMethod = ShippingMethod.STANDARD,
    ) -> ShipmentQuote:
        """Return a shipping quote for a destination, weight and method."""
        zone = self._zone_for_country(country)
        base = _ZONE_BASE[zone]
        per_tier = _ZONE_PER_TIER[zone]
        tiers = self._weight_tiers(weight_grams)
        cost_minor = base + per_tier * tiers + _METHOD_SURCHARGE[method]

        transit = _TRANSIT_DAYS[zone][method]
        eta = add_business_days(utcnow().date(), transit)
        return ShipmentQuote(
            method=method,
            cost=Money(cost_minor, "USD"),
            transit_days=transit,
            estimated_delivery=eta,
            zone=zone,
        )

    def estimate_delivery(
        self,
        country: str,
        method: ShippingMethod = ShippingMethod.STANDARD,
        *,
        ship_from: Optional[date] = None,
    ) -> date:
        """Return the estimated delivery date for a destination and method."""
        zone = self._zone_for_country(country)
        transit = _TRANSIT_DAYS[zone][method]
        start = ship_from or utcnow().date()
        return add_business_days(start, transit)

    def options(self, country: str, weight_grams: int) -> Iterable[ShipmentQuote]:
        """Return quotes for every shipping method to a destination."""
        return [self.quote(country, weight_grams, method)
                for method in ShippingMethod]

    def qualifies_for_free_shipping(self, subtotal: Money) -> bool:
        return subtotal >= FREE_SHIPPING_THRESHOLD
