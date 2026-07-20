from datetime import date

from mercato.shipping import ShippingMethod, ShippingService


def test_shipping_quote_is_available_for_ireland():
    quote = ShippingService().quote("Ireland", weight_grams=500)

    assert quote.method is ShippingMethod.STANDARD
    assert quote.cost.currency == "USD"
    assert quote.transit_days > 0
    assert isinstance(quote.estimated_delivery, date)
