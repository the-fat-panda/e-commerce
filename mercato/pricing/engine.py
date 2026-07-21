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


@dataclass(frozen=True)
class Settlement:
    """The final amount a customer owes after store credit is applied."""

    currency: str
    subtotal: Money
    discount: Money
    tax: Money
    shipping: Money
    credit_applied: Money
    credit_remaining: Money
    amount_due: Money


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

        Free-shipping incentive
        -----------------------
        Larger orders earn a reduced shipping fee, keyed off the *discounted*
        subtotal (subtotal minus any discount):

            discounted subtotal >= $350  ->  shipping is free
            discounted subtotal >= $250  ->  25% off the shipping fee
            discounted subtotal >= $150  ->  50% off the shipping fee
            otherwise                    ->  the full shipping fee applies

        The tiers are checked from the highest threshold downward, so an order
        always receives the best incentive it qualifies for. The resulting
        (reduced) fee is what is added to the total and reported as
        ``shipping``.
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

        # Free-shipping incentive tiers (see contract above), keyed off the
        # discounted subtotal and checked from the highest tier downward.
        free_min = Money.of("350", currency)
        quarter_off_min = Money.of("250", currency)
        half_off_min = Money.of("150", currency)
        if discounted >= half_off_min:
            shipping_due = shipping.scale("0.5")
        elif discounted >= quarter_off_min:
            shipping_due = shipping.scale("0.75")
        elif discounted >= free_min:
            shipping_due = Money.zero(currency)
        else:
            shipping_due = shipping

        total = discounted + tax + shipping_due

        return Quote(
            currency=currency,
            subtotal=subtotal,
            discount=discount,
            tax=tax,
            shipping=shipping_due,
            total=total,
            coupon_code=applied[0].code if applied else None,
        )

    def settle(
        self,
        lines: List[PricingLine],
        *,
        coupon: Optional[Coupon] = None,
        coupons: Optional[List[Coupon]] = None,
        shipping: Optional[Money] = None,
        region: Optional[str] = None,
        store_credit: Optional[Money] = None,
    ) -> Settlement:
        """Settle an order to a final amount due, applying store credit.

        Store credit (gift-card balance, refunds-as-credit, loyalty credit)
        settles an order through a fixed waterfall. Each step runs on the
        running balance from the previous step, in this exact order:

          1. Merchandise subtotal = sum of the line totals.
          2. Subtract order-level discount (coupons) from the subtotal.
          3. Add sales tax, charged on the discounted subtotal.
          4. Add the shipping fee, giving the gross amount due.
          5. Subtract store credit LAST, from that gross amount. Store credit
             is a form of payment, not a discount: it is applied after tax and
             shipping and therefore never lowers the tax the customer owes.

        Credit is applied up to the gross amount due (it can settle an order to
        zero but never below); any unused balance is returned as
        ``credit_remaining``.
        """
        currency = lines[0].unit_price.currency if lines else self.currency
        shipping = shipping or Money.zero(currency)
        credit = store_credit or Money.zero(currency)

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

        # Redeem the customer's store credit against the merchandise balance,
        # then tax and ship whatever is left for them to pay.
        credit_applied = credit if credit <= discounted else discounted
        net = discounted - credit_applied
        tax = self.tax_policy.tax_on(net, region=region)
        amount_due = net + tax + shipping
        credit_remaining = credit - credit_applied

        return Settlement(
            currency=currency,
            subtotal=subtotal,
            discount=discount,
            tax=tax,
            shipping=shipping,
            credit_applied=credit_applied,
            credit_remaining=credit_remaining,
            amount_due=amount_due,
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
