# Mercato

**Mercato** is a lightweight, framework-agnostic commerce and order-management
backend for Python. It provides the domain services a small online store needs —
a product catalog, inventory with stock reservations, a shopping cart, a pricing
engine (discounts, coupons and tax), the full order lifecycle, simulated
payments, customer accounts, shipping estimates and product reviews — with no
web framework, database, or third-party services required.

Everything runs on plain Python objects and in-memory repositories, so Mercato
embeds cleanly inside a web app, a CLI, a background worker, or a test suite.

---

## Why Mercato

- **Batteries-included domain model.** Products, variants, categories, stock
  holds, carts, coupons, tax policies, orders, payments, shipping zones and
  reviews are all modelled out of the box.
- **Correct money handling.** All amounts are integer minor units with an
  explicit currency; conversions round the way a till does. No floats in your
  totals.
- **No runtime dependencies.** Pure standard-library Python. The only dev
  dependency is `pytest`.
- **Composable services.** Each domain is an independent service; the `Mercato`
  application object wires them together for you.

---

## Installation

```bash
pip install -r requirements.txt   # just pytest, for running the test suite
```

Mercato itself needs nothing beyond the standard library and supports Python
3.9+.

---

## Quickstart

```python
from decimal import Decimal
from mercato.app import Mercato
from mercato.money import Money
from mercato.pricing.tax import TaxPolicy

# Wire up a store (8% flat sales tax here).
store = Mercato(tax_policy=TaxPolicy(default_rate=Decimal("0.08")))

# Stock the catalog.
store.catalog.add_category("Gear")
store.catalog.create_product(
    "Insulated Water Bottle", Money.of("34.00"), "gear",
    sku="BOTL-1", weight_grams=480,
)
store.inventory.receive("BOTL-1", 100)

# Register a customer and give them an address.
user = store.users.register("jordan@example.com", "Jordan Rivera")
store.users.add_address(
    user.id, line1="500 Alpine Way", city="Denver", state="CO",
    postal_code="80202", country="US", make_default=True,
)

# Build a cart and check out.
cart = store.new_cart(owner_id=user.id)
store.carts.add_item(cart, "BOTL-1", 2)

order = store.orders.checkout(cart, user_id=user.id,
                              address=user.default_address())
store.orders.pay(order.id, "4111 1111 1111 1234")
store.orders.fulfill(order.id)

print(order.status.value)            # -> "fulfilled"
print(order.pricing.total.format())  # -> "$73.44"  (2 x $34.00 + 8% tax)
```

Run the bundled end-to-end demo:

```bash
python -m mercato demo
# or explore the seeded catalog
python -m mercato catalog backpack
```

---

## Architecture

Mercato is organised as a set of independent domain packages under `mercato/`:

| Package            | Responsibility                                             |
|--------------------|------------------------------------------------------------|
| `mercato.money`    | Immutable `Money` value type and rounding                  |
| `mercato.catalog`  | Products, variants, categories, SKU resolution, search     |
| `mercato.inventory`| On-hand stock, reservations (holds), fulfilment            |
| `mercato.cart`     | Shopping carts, line options, coupons, totals              |
| `mercato.pricing`  | Discounts, coupons, tax policy, the checkout pricing engine|
| `mercato.orders`   | Order lifecycle: draft → pending → paid → fulfilled/refunded|
| `mercato.payments` | Simulated card gateway and payment/refund records          |
| `mercato.users`    | Customer accounts and the address book                     |
| `mercato.shipping` | Shipping zones, rate cards, delivery-date estimates        |
| `mercato.reviews`  | Product reviews and rating aggregates                       |
| `mercato.utils`    | Pagination, validation, id/slug and business-date helpers  |

The `mercato.app.Mercato` object is a composition root: it constructs every
service with its dependencies wired in, so applications reach services through a
single object (`store.catalog`, `store.orders`, and so on).

### The order lifecycle

```
draft ─▶ pending ─▶ paid ─▶ fulfilled
             │         │
             ▼         ▼
         cancelled   refunded
```

- **checkout** reserves stock (a *hold*) for each line and freezes a pricing
  snapshot.
- **pay** authorises and captures the payment.
- **fulfill** commits the holds, physically decrementing stock.
- **cancel** releases holds on an unfulfilled order.
- **refund** returns money to the customer and stock to inventory.

### Money

`Money` stores integer minor units plus a currency and only permits arithmetic
between matching currencies:

```python
from mercato.money import Money
Money.of("19.99")            # $19.99  -> 1999 minor units
Money.of("19.99") * 3        # $59.97
Money.of("100").scale("0.08")  # 8% -> $8.00, rounded half-up
Money.of("10").allocate([1, 1, 1])  # split $10 three ways: $3.34/$3.33/$3.33
```

---

## Running the tests

```bash
pytest
```

The suite covers the catalog, inventory, cart, pricing, orders, payments,
users, shipping, reviews and shared utilities, plus end-to-end integration
journeys through the composed application.

---

## License

MIT.
