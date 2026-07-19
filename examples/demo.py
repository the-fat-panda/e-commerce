"""A runnable end-to-end demo of a Mercato store.

Run with ``python -m examples.demo``. It seeds a store, registers a customer,
builds a cart, checks out, pays, fulfils and prints the order along the way —
a quick smoke test that the whole stack hangs together.
"""

from __future__ import annotations

from mercato.app import create_app
from mercato.shipping.models import ShippingMethod
from examples.seed import seed


def main() -> None:
    app = create_app()
    store = seed(app)

    customer = app.users.register("jordan@example.com", "Jordan Rivera")
    app.users.add_address(
        customer.id,
        line1="500 Alpine Way",
        line2="Unit 4",
        city="Denver",
        state="CO",
        postal_code="80202",
        country="US",
        make_default=True,
    )
    print(f"Customer: {customer.name} <{customer.email}>")

    cart = app.new_cart(owner_id=customer.id)
    app.carts.add_item(cart, "GEAR-BOTL-020", 2)
    app.carts.add_item(cart, "APP-TEE-001", 1)
    app.carts.add_item(cart, "GEAR-LAMP-023", 1)
    app.carts.apply_coupon(cart, store.coupons["SAVE10"])

    quote = app.carts.preview(cart)
    print("\nCart preview")
    for key, value in app.pricing.summarize(quote).items():
        print(f"  {key:>10}: {value}")

    # Shipping estimate to the customer's address.
    total_weight = sum(
        app.catalog.resolve(line.sku).weight_grams * line.quantity
        for line in cart.lines
    )
    ship_quote = app.shipping.quote("US", total_weight, ShippingMethod.STANDARD)
    print(f"\nShipping ({ship_quote.method.value}): {ship_quote.cost.format()} "
          f"— arrives ~{ship_quote.estimated_delivery}")

    address = customer.default_address()
    order = app.orders.checkout(cart, user_id=customer.id, address=address)
    print(f"\nPlaced order {order.id}: {app.orders.describe(order.id)}")
    print(f"  status={order.status.value} total={order.pricing.total.format()}")

    payment = app.orders.pay(order.id, "4111 1111 1111 1234")
    print(f"  paid via card ****{payment.last4} → {order.status.value}")

    app.orders.fulfill(order.id)
    print(f"  fulfilled → {order.status.value}")

    print("\nReceipt")
    receipt = app.orders.receipt(order.id)
    for line in receipt["lines"]:
        print(f"  {line['quantity']}x {line['name']:<28} {line['line_total']}")
    print(f"  {'TOTAL':<31} {receipt['total']}")


if __name__ == "__main__":
    main()
