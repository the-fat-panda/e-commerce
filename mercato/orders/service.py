"""Order service: the full order lifecycle.

This service ties the other domains together. Placing an order reserves stock
through the inventory service, prices the cart through the pricing engine, and
records an immutable pricing snapshot. Later transitions — pay, fulfil, cancel,
refund — move the order through its lifecycle and drive the corresponding
inventory and payment side effects.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from mercato.cart.models import Cart
from mercato.cart.service import CartService
from mercato.catalog.service import CatalogService
from mercato.errors import ConflictError, NotFoundError, ValidationError
from mercato.inventory.service import InventoryService
from mercato.money import Money
from mercato.orders.models import Order, OrderLine, OrderPricing, OrderStatus
from mercato.payments.models import Refund
from mercato.payments.service import PaymentService
from mercato.users.models import Address
from mercato.utils.ids import new_id
from mercato.utils.pagination import Page, paginate


class OrderService:
    """Creates and advances orders across their lifecycle."""

    def __init__(
        self,
        catalog: CatalogService,
        inventory: InventoryService,
        payments: PaymentService,
        carts: CartService,
    ) -> None:
        self.catalog = catalog
        self.inventory = inventory
        self.payments = payments
        self.carts = carts
        self._orders: Dict[str, Order] = {}

    # -- lookup ----------------------------------------------------------
    def get(self, order_id: str) -> Order:
        order = self._orders.get(order_id)
        if order is None:
            raise NotFoundError(f"Order {order_id} not found")
        return order

    def list_for_user(self, user_id: str, *, page: int = 1,
                      per_page: int = 20) -> Page[Order]:
        orders = [o for o in self._orders.values() if o.user_id == user_id]
        orders.sort(key=lambda o: o.created_at, reverse=True)
        return paginate(orders, page=page, per_page=per_page)

    # -- creation --------------------------------------------------------
    def create_draft(self, user_id: Optional[str] = None,
                     currency: str = "USD") -> Order:
        """Create an empty draft order to be built up line by line."""
        order = Order(
            id=new_id("order"),
            user_id=user_id,
            currency=currency,
            status=OrderStatus.DRAFT,
        )
        self._orders[order.id] = order
        return order

    def checkout(
        self,
        cart: Cart,
        *,
        user_id: Optional[str] = None,
        address: Optional[Address] = None,
        region: Optional[str] = None,
        shipping: Optional[Money] = None,
    ) -> Order:
        """Turn a cart into a PENDING order, reserving stock for each line."""
        if cart.is_empty():
            raise ValidationError("cannot check out an empty cart")

        quote = self.carts.preview(cart, shipping=shipping, region=region)
        order = Order(
            id=new_id("order"),
            user_id=user_id,
            currency=cart.currency,
            status=OrderStatus.PENDING,
            shipping_address=address,
            coupon_codes=[c.code for c in cart.coupons],
        )

        for line in cart.lines:
            hold = self.inventory.reserve(line.sku, line.quantity)
            order.holds[line.sku] = hold.id
            order.lines.append(
                OrderLine(
                    sku=line.sku,
                    product_id=line.product_id,
                    name=line.name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                    options=list(line.options),
                    hold_id=hold.id,
                )
            )

        order.pricing = OrderPricing(
            currency=quote.currency,
            subtotal=quote.subtotal,
            discount=quote.discount,
            tax=quote.tax,
            shipping=quote.shipping,
            total=quote.total,
        )
        self._orders[order.id] = order
        return order

    # -- lifecycle -------------------------------------------------------
    def pay(self, order_id: str, card_number: str):
        order = self.get(order_id)
        if order.status != OrderStatus.PENDING:
            raise ConflictError(f"order {order_id} is not awaiting payment")
        payment = self.payments.charge(order.id, order.pricing.total, card_number)
        order.status = OrderStatus.PAID
        return payment

    def fulfill(self, order_id: str) -> Order:
        order = self.get(order_id)
        if order.status != OrderStatus.PAID:
            raise ConflictError(f"order {order_id} cannot be fulfilled from "
                                f"{order.status.value}")
        for line in order.lines:
            if line.hold_id is not None:
                self.inventory.commit(line.hold_id)
                line.fulfilled = True
        order.status = OrderStatus.FULFILLED
        return order

    def cancel(self, order_id: str) -> Order:
        """Cancel an unfulfilled order, releasing its stock reservations."""
        order = self.get(order_id)
        if order.status in (OrderStatus.FULFILLED, OrderStatus.CANCELLED,
                            OrderStatus.REFUNDED):
            raise ConflictError(f"order {order_id} cannot be cancelled from "
                                f"{order.status.value}")
        for line in order.lines:
            hold_id = order.holds.get(line.product_id)
            if hold_id is not None:
                self.inventory.release(hold_id)
        order.status = OrderStatus.CANCELLED
        return order

    def refund_order(self, order_id: str, amount: Optional[Money] = None,
                     reason: str = "") -> Refund:
        """Refund an order and return its stock to sellable inventory."""
        order = self.get(order_id)
        if order.status not in (OrderStatus.PAID, OrderStatus.FULFILLED,
                                OrderStatus.REFUNDED):
            raise ConflictError(f"order {order_id} is not refundable from "
                                f"{order.status.value}")
        if order.pricing is None:
            raise ConflictError(f"order {order_id} has no pricing to refund")

        amount = amount or order.pricing.total
        refund = Refund(id=new_id("ref"), amount=amount, reason=reason)
        order.refunds.append(refund)
        for line in order.lines:
            self.inventory.restock(line.sku, line.quantity)
        order.status = OrderStatus.REFUNDED
        return refund

    # -- reorder ---------------------------------------------------------
    def reorder(self, order_id: str) -> Cart:
        """Build a fresh cart from a past order so the customer can buy again."""
        order = self.get(order_id)
        cart = self.carts.new_cart(currency=order.currency,
                                   owner_id=order.user_id)
        cart.lines = list(order.lines)
        return cart

    # -- presentation ----------------------------------------------------
    def _build_title(self, order: Order) -> str:
        first = order.lines[0]
        if len(order.lines) == 1:
            return first.name
        return f"{first.name} + {len(order.lines) - 1} more item(s)"

    def describe(self, order_id: str) -> str:
        """Return a short human-readable title for an order."""
        order = self.get(order_id)
        return self._build_title(order)

    def receipt(self, order_id: str) -> Dict[str, object]:
        """Build a detailed, itemised receipt for an order.

        Line prices are resolved for display and the totals recomputed so the
        receipt always reflects up-to-date product information.
        """
        order = self.get(order_id)
        currency = order.currency
        subtotal = Money.zero(currency)
        lines: List[Dict[str, object]] = []
        for line in order.lines:
            current = self.catalog.resolve(line.sku)
            line_total = current.price * line.quantity
            subtotal = subtotal + line_total
            lines.append({
                "name": line.name,
                "quantity": line.quantity,
                "unit_price": current.price.format(),
                "line_total": line_total.format(),
            })

        pricing = order.pricing
        total = subtotal + pricing.tax + pricing.shipping - pricing.discount
        return {
            "order_id": order.id,
            "title": self._build_title(order),
            "status": order.status.value,
            "lines": lines,
            "subtotal": subtotal.format(),
            "discount": pricing.discount.format(),
            "tax": pricing.tax.format(),
            "shipping": pricing.shipping.format(),
            "total": total.format(),
        }
