"""The checkout pricing engine.

The engine turns a list of :class:`PricingLine` rows plus an optional coupon,
shipping fee and tax context into a single :class:`Quote`. A quote is the
authoritative breakdown used to charge the customer and to populate an order:
subtotal, discount, tax, shipping and grand total.

Keeping this in one place means the cart preview, the checkout page and the
final order all price identically — they each build pricing lines and ask the
engine for a quote.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from mercato.money import Money
from mercato.pricing.discounts import Coupon, discount_for
from mercato.pricing.tax import TaxPolicy


@dataclass(frozen=True)
class PricingLine:
    """A single priced row fed into the engine."""

    sku: str
    name: str
    unit_price: Money
    quantity: int

    @property
    def line_total(self) -> Money:
        return self.unit_price * self.quantity


@dataclass(frozen=True)
class Quote:
    """An immutable pricing breakdown."""

    currency: str
    subtotal: Money
    discount: Money
    tax: Money
    shipping: Money
    total: Money
    coupon_code: Optional[str] = None

    @property
    def discounted_subtotal(self) -> Money:
        return self.subtotal - self.discount


class PricingEngine:
    """Prices a set of lines into a :class:`Quote`."""

    def __init__(self, tax_policy: Optional[TaxPolicy] = None,
                 currency: str = "USD") -> None:
        self.tax_policy = tax_policy or TaxPolicy()
        self.currency = currency

    def quote(
        self,
        lines: List[PricingLine],
        *,
        coupon: Optional[Coupon] = None,
        coupons: Optional[List[Coupon]] = None,
        shipping: Optional[Money] = None,
        region: Optional[str] = None,
    ) -> Quote:
        """Price *lines* into a :class:`Quote`.

        Accepts either a single ``coupon`` or a list of ``coupons`` (stacked
        promotions are summed against the subtotal). Passing both merges them.
        """
        currency = lines[0].unit_price.currency if lines else self.currency
        shipping = shipping or Money.zero(currency)

        applied: List[Coupon] = list(coupons) if coupons else []
        if coupon is not None:
            applied.append(coupon)

        subtotal = Money.zero(currency)
        for line in lines:
            subtotal = subtotal + line.line_total

        discount = Money.zero(currency)
        for c in applied:
            discount = discount + discount_for(c, subtotal)
        if discount > subtotal:
            discount = subtotal

        discounted = subtotal - discount
        tax = self.tax_policy.tax_on(subtotal, region=region)
        total = discounted + tax + shipping

        return Quote(
            currency=currency,
            subtotal=subtotal,
            discount=discount,
            tax=tax,
            shipping=shipping,
            total=total,
            coupon_code=applied[0].code if applied else None,
        )

    def summarize(self, quote: Quote) -> Dict[str, str]:
        """Return a human-facing breakdown of a quote for display.

        Includes a "you saved" percentage so the storefront can show shoppers
        how much a coupon knocked off their order.
        """
        savings_percent = quote.discount.minor / quote.subtotal.minor * 100
        return {
            "subtotal": quote.subtotal.format(),
            "discount": quote.discount.format(),
            "tax": quote.tax.format(),
            "shipping": quote.shipping.format(),
            "total": quote.total.format(),
            "you_saved": f"{savings_percent:.0f}%",
        }
