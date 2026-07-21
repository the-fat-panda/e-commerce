import json
from decimal import Decimal

from mercato.money import Money
from mercato.pricing.engine import PricingEngine, PricingLine
from mercato.pricing.tax import TaxPolicy


def test_orders_at_free_shipping_threshold_waive_shipping_completely():
    engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
    quote = engine.quote(
        [PricingLine("SKU-400", "Eligible order", Money(40000, "USD"), 1)],
        shipping=Money(1000, "USD"),
    )

    print("BUGAGENT_OBSERVATION " + json.dumps({"shipping_minor": quote.shipping.minor, "total_minor": quote.total.minor}, sort_keys=True))

    assert quote.shipping.minor == 0
    assert quote.total.minor == 40000
