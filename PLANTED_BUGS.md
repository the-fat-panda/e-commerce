# PLANTED_BUGS.md — Private Answer Key

> **Do not ship this file.** It documents 15 deliberately planted bugs in the
> Mercato codebase for use as a bug-reproduction test target. Line numbers are
> accurate as of the committed code; function names are the durable reference if
> lines drift.

## Distribution

| Type | Count | IDs |
|------|-------|-----|
| Easy (clear crash) | 4 | E1, E2, E3, E4 |
| Sequence-dependent | 4 | Q1, Q2, Q3, Q4 |
| Silent wrong-output | 4 (+2) | S1, S2, S3, S4, **S5**, **S6** |
| Cross-file interaction | 3 | C1, C2, C3 |

> **S5** and **S6** are additional silent bugs added after the original 15,
> purpose-built for reliable agent reproduction: silent wrong number + an
> explicit in-code contract + a genuinely multi-line fix, modelled on S2.
> **S6** is specifically reachable through the *same* `PricingEngine.quote()`
> call the agent already used for S2 — no new method, object, or keyword to
> discover.

## Quick index

| ID | Name | File · function | Symptom class |
|----|------|-----------------|---------------|
| E1 | Unsupported shipping country | `shipping/service.py` · `_zone_for_country` | KeyError |
| E2 | $0 order summary | `pricing/engine.py` · `summarize` | ZeroDivisionError |
| E3 | Empty/draft order title | `orders/service.py` · `_build_title` | IndexError |
| E4 | Address missing a line | `users/service.py` · `format_address` | TypeError |
| S1 | Coupon minimum boundary | `pricing/discounts.py` · `meets_minimum` | wrong total |
| S2 | Tax on pre-discount subtotal | `pricing/engine.py` · `quote` | wrong total |
| S3 | Pagination last page lost | `utils/pagination.py` · `paginate` | wrong count |
| S4 | Discount rounding truncates | `pricing/discounts.py` · `_apply_percentage` | wrong total |
| S5 | Store credit applied before tax | `pricing/engine.py` · `settle` | wrong tax/total |
| S6 | Free-shipping tiers checked low→high | `pricing/engine.py` · `quote` | wrong shipping/total |
| Q1 | Reorder mutates old order | `orders/service.py` · `reorder` | corrupted data |
| Q2 | Coupon applies twice | `cart/models.py` · `apply_coupon` | wrong total |
| Q3 | Stale cart subtotal after remove | `cart/models.py` · `remove_line` | wrong total |
| Q4 | Double refund | `orders/service.py` · `refund_order` | double charge/credit |
| C1 | Cancel leaves stock reserved | `orders/service.py` · `cancel` ↔ inventory | phantom OOS |
| C2 | Add-on fee dropped at checkout | `cart/service.py` · `to_pricing_lines` ↔ pricing | wrong total |
| C3 | Receipt uses live price | `orders/service.py` · `receipt` ↔ catalog | wrong total |

---

# EASY — clear crashes

## E1 — Shipping to an unsupported country crashes

- **Type:** easy (KeyError)
- **File / function:** `mercato/shipping/service.py` · `ShippingService._zone_for_country` (line 90). Reached from `estimate_delivery`, `quote`, and `options`.
- **Trigger:** Request any shipping quote or estimate for a country that isn't in `COUNTRY_TO_ZONE`. Supported keys are US/USA, CA, MX, GB/UK, DE, FR, IT, AU, JP, IN (plus a few full names). Any other real country triggers it, e.g.:
  ```python
  ShippingService().estimate_delivery("IE")          # Ireland
  ShippingService().quote("NL", 300)                 # Netherlands
  ```
- **Correct behavior:** Fall back to a default/international zone (or raise a clean, handled "we don't ship there" `ValidationError`).
- **Actual behavior:** `return COUNTRY_TO_ZONE[code]` raises `KeyError: 'IE'`, which bubbles up as an unhandled crash at checkout.
- **Vague ticket:** *"The website crashes when I try to get shipping to Ireland. Everything's fine shipping inside the US but as soon as I pick my country it just errors out."*

## E2 — A $0.00 order crashes the price summary

- **Type:** easy (ZeroDivisionError)
- **File / function:** `mercato/pricing/engine.py` · `PricingEngine.summarize` (line 113).
- **Trigger:** Summarize a quote whose **subtotal is zero** — e.g. a cart that contains only free ($0.00) items:
  ```python
  q = engine.quote([PricingLine("FREE", "Free sample", Money.of("0"), 1)])
  engine.summarize(q)
  ```
- **Correct behavior:** Report `you_saved` as `0%` when there's nothing to divide by.
- **Actual behavior:** `savings_percent = quote.discount.minor / quote.subtotal.minor * 100` divides by zero → `ZeroDivisionError`.
- **Vague ticket:** *"If my cart adds up to $0 (I only had free promo items in it) the checkout page just crashes instead of letting me place the order."*

## E3 — Viewing an empty / draft order crashes

- **Type:** easy (IndexError)
- **File / function:** `mercato/orders/service.py` · `OrderService._build_title` (line 184). Reached from `describe` and `receipt`.
- **Trigger:** Create a draft order (which legitimately starts empty) and then ask for its title or receipt:
  ```python
  d = orders.create_draft(user_id)
  orders.describe(d.id)      # or orders.receipt(d.id)
  ```
- **Correct behavior:** Produce a sensible title for an order with zero lines (e.g. "Empty order").
- **Actual behavior:** `first = order.lines[0]` raises `IndexError: list index out of range`.
- **Vague ticket:** *"I started a new order and before I added anything the page blew up with an error. Same thing if I open an order that has nothing in it."*

## E4 — An address without an apartment/second line crashes formatting

- **Type:** easy (TypeError)
- **File / function:** `mercato/users/service.py` · `format_address` (the list built at lines 22–27; failure on `address.line2` at line 24).
- **Trigger:** Format any address whose optional `line2` (or `state`) is `None` — extremely common (no apartment number, or a country with no state/province):
  ```python
  addr = Address(id="a", line1="10 Downing St", city="London",
                 postal_code="SW1A 2AA", country="UK")  # no line2, no state
  format_address(addr)
  ```
- **Correct behavior:** Omit missing optional lines and render the rest.
- **Actual behavior:** `"\n".join([...])` over a list containing `None` raises `TypeError: sequence item 1: expected str instance, NoneType found`.
- **Vague ticket:** *"Whenever the app tries to show or print my saved address it errors out. I think it's because I didn't put anything in the second address line — I don't have an apartment number."*

---

# SEQUENCE-DEPENDENT

## Q1 — "Buy it again" corrupts the original order

- **Type:** sequence
- **File / function:** `mercato/orders/service.py` · `OrderService.reorder` (line 179): `cart.lines = list(order.lines)`.
- **Trigger (exact sequence):**
  1. Place an order `O` (e.g. 3 × a SKU).
  2. `cart = orders.reorder(O.id)`.
  3. Modify the new cart: `cart.update_quantity(sku, 9)` (or add the same SKU again).
  4. Inspect `O.lines[0].quantity` → it is now **9**.
- **Correct behavior:** The reordered cart holds **copies**; editing it must not touch the historical order.
- **Actual behavior:** `list(order.lines)` makes a new list but shares the same `OrderLine` objects. The cart mutates those shared objects, silently rewriting the past order's quantities.
- **Vague ticket:** *"I used 'buy it again' on an old order, then changed the quantity before checking out. Afterwards my ORIGINAL order in my history showed the new quantity — it changed a past order I already received."*

## Q2 — The same promo code applies more than once

- **Type:** sequence
- **File / function:** `mercato/cart/models.py` · `Cart.apply_coupon` (line 111): `self.coupons.append(coupon)` (via `CartService.apply_coupon`). The engine sums the discount over every coupon in the list.
- **Trigger (exact sequence):** Apply the **same** coupon twice, then preview/checkout:
  ```python
  carts.apply_coupon(cart, SAVE10)
  carts.apply_coupon(cart, SAVE10)   # again
  carts.preview(cart).discount
  ```
- **Correct behavior:** Re-applying an already-applied code is a no-op; a coupon discounts at most once.
- **Actual behavior:** It's appended again; the discount stacks.
- **Exact numbers:** $100.00 cart, `SAVE10` (10%) applied twice → **discount $20.00, total $80.00**. Correct: **discount $10.00, total $90.00**.
- **Vague ticket:** *"I accidentally hit 'apply' on my 10%-off code twice and it took 20% off instead. Free money for me, but that can't be right."*

## Q3 — Removing an item leaves it in the total

- **Type:** sequence (state/caching)
- **File / function:** `mercato/cart/models.py` · `Cart.remove_line` (line 99) fails to invalidate the memoized subtotal used by `Cart.subtotal` (lines 120–127); `add_line`/`update_quantity` do invalidate it (line 74).
- **Trigger (exact sequence — the read in step 3 is essential, it primes the cache):**
  1. `carts.add_item(cart, A, 1)`  (A = $10)
  2. `carts.add_item(cart, B, 1)`  (B = $20)
  3. `cart.subtotal()`  → **$30.00** (this call caches the total)
  4. `cart.remove_line(B)`
  5. `cart.subtotal()`  → still **$30.00**
- **Correct behavior:** After removing B, subtotal recomputes to **$10.00**.
- **Actual behavior:** `remove_line` edits the line list but never clears `_subtotal_cache`, so the stale $30.00 is returned until the next `add`/`update`. Checkout prices from this stale subtotal → the customer is charged for the removed item.
- **Exact numbers:** After the sequence above, `cart.subtotal()` returns **$30.00**; correct is **$10.00** (off by the $20.00 removed item).
- **Vague ticket:** *"I deleted an item from my cart but the total didn't go down, and I ended up getting charged for the thing I removed."*

## Q4 — An order can be refunded twice

- **Type:** sequence
- **File / function:** `mercato/orders/service.py` · `OrderService.refund_order` (lines 157–159). The refundable-status guard includes `OrderStatus.REFUNDED`, so an already-refunded order is still considered refundable; there is no "already refunded" check.
- **Trigger (exact sequence):**
  ```python
  orders.checkout(cart); orders.pay(id, card); orders.fulfill(id)
  orders.refund_order(id)   # full refund
  orders.refund_order(id)   # succeeds again
  ```
- **Correct behavior:** The second refund must be rejected (the order is already fully refunded); stock is restocked once.
- **Actual behavior:** The second call is allowed: another `Refund` is appended and every line is restocked a second time.
- **Exact numbers:** Order total **$21.60**. After two refunds: `order.refunded_total` = **$43.20** (2×), and each item's on-hand stock is credited **twice**.
- **Vague ticket:** *"A customer says they got refunded twice for one return. Our stock numbers also look inflated for those items afterward."*

---

# SILENT — wrong output, no crash

## S1 — Coupon minimum-spend boundary is off (`>` vs `>=`)

- **Type:** silent
- **File / function:** `mercato/pricing/discounts.py` · `meets_minimum` (line 69): `return subtotal.minor > coupon.min_spend.minor`.
- **Trigger:** A coupon with `min_spend == X` on a cart whose subtotal is **exactly X**.
- **Correct behavior:** "Minimum spend $X" means $X qualifies (`>=`); the discount applies.
- **Actual behavior:** Strict `>` rejects the exactly-at-threshold cart, silently granting no discount.
- **Exact numbers:**
  - `SPRING5` ($5 off, min $25) on a **$25.00** cart → correct discount **$5.00** (total $20.00); actual **$0.00** (total $25.00).
  - `WELCOME15` (15%, min $40) on a **$40.00** cart → correct discount **$6.00**; actual **$0.00**.
- **Vague ticket:** *"My coupon says '$5 off orders of $25 and up' but when my cart is exactly $25 it won't apply. I have to add more stuff to get it to work, which defeats the point."*

## S2 — Sales tax is charged on the pre-discount subtotal

- **Type:** silent
- **File / function:** `mercato/pricing/engine.py` · `PricingEngine.quote` (line 94): `tax = self.tax_policy.tax_on(subtotal, ...)` uses the **pre-discount** subtotal.
- **Trigger:** Any quote that has **both** a coupon that applies **and** a non-zero tax rate.
- **Correct behavior:** Tax applies to the discounted subtotal (store policy, documented in `tax.py`): `tax_on(subtotal - discount)`.
- **Actual behavior:** Tax is computed on the full subtotal, so the customer is over-taxed by `discount × rate`.
- **Exact numbers:** Subtotal **$50.00**, 10% coupon (**–$5.00**), 8% tax.
  - Correct: tax on $45.00 = **$3.60**, total **$48.60**.
  - Actual: tax on $50.00 = **$4.00**, total **$49.00** (overcharged **$0.40**).
- **Vague ticket:** *"I'm pretty sure I'm being charged too much tax when I use a discount code. The tax doesn't seem to go down even though my discount did."*

## S3 — Pagination drops the last partial page

- **Type:** silent
- **File / function:** `mercato/utils/pagination.py` · `paginate` (line 60): `total_pages = total // per_page` (floor instead of ceiling); `has_next` is derived from it. Used by `catalog.search`, `orders.list_for_user`, `reviews.list_for_product`.
- **Trigger:** A result set whose size is **not** a multiple of `per_page` (a partial final page).
- **Correct behavior:** `total_pages = ceil(total / per_page)`. For 25 items at 10/page → **3** pages; page 2 has `has_next == True`.
- **Actual behavior:** `25 // 10 == 2` pages; on page 2 `has_next` is `2 < 2 == False`, so a pager that trusts this metadata never reveals items **21–25**.
- **Exact numbers:** 25 items, `per_page=10` → `total_pages` reported **2** (correct **3**); the final **5** items are unreachable via next-page navigation.
- **Vague ticket:** *"The last few products in a category just don't show up. The pager stops one page early — I know there are more items than it's letting me see."*

## S4 — Percentage discounts truncate instead of rounding

- **Type:** silent
- **File / function:** `mercato/pricing/discounts.py` · `_apply_percentage` (line 75): `return Money(hundredths // 100, ...)` floors the result.
- **Trigger:** A percentage coupon on a subtotal where `subtotal_minor × percent` is not a whole multiple of 100 (i.e. the discount has a fractional cent).
- **Correct behavior:** Round half-up to the nearest cent.
- **Actual behavior:** Integer floor division drops the fraction, under-discounting by up to a cent (customer overpays).
- **Exact numbers:**
  - 10% off **$9.99** (999) → correct **$1.00** (100); actual **$0.99** (99). Customer overpays **$0.01**.
  - 10% off **$2.99** (299) → correct **$0.30**; actual **$0.29**.
- **Vague ticket:** *"The math on my discount is a hair off. My 10%-off code takes off a penny less than 10% every time. Small, but it's wrong."*

## S5 — Store credit is applied before tax, shrinking the tax base

- **Type:** silent wrong-output (added post-hoc; built to mirror S2's reliable pattern — silent + documented contract + simple `PricingEngine` setup).
- **File / function:** `mercato/pricing/engine.py` · `PricingEngine.settle`.
- **Documented contract (the in-code spec the buggy code violates):** the `settle` docstring spells out the settlement waterfall. Key lines:
  - line 139: *"3. Add sales tax, charged on the discounted subtotal."*
  - lines 141–143: *"5. Subtract store credit LAST, from that gross amount. Store credit is a form of payment, not a discount: it is applied after tax and shipping and therefore never lowers the tax the customer owes."*
- **The bug (violates its own docstring):** lines 168–172 redeem the store credit against the **discounted merchandise** *before* tax, then tax the post-credit remainder:
  ```python
  credit_applied = credit if credit <= discounted else discounted
  net = discounted - credit_applied
  tax = self.tax_policy.tax_on(net, region=region)   # tax on the post-credit base
  amount_due = net + tax + shipping
  ```
  This makes step 5 happen at step 2's position, so store credit shrinks the taxable base — exactly what the docstring says must never happen.
- **Confirmed:** silent (no exception; `settle` returns a well-formed `Settlement`), and there **is** a repository-owned contract (the `settle` docstring), so a grounded agent should return REPRODUCED, not INCONCLUSIVE.
- **Trigger (simple public-API call — same instantiation as the tax bug):**
  ```python
  from decimal import Decimal
  from mercato.money import Money
  from mercato.pricing.engine import PricingEngine, PricingLine
  from mercato.pricing.tax import TaxPolicy

  engine = PricingEngine(TaxPolicy(default_rate=Decimal("0.10")))
  s = engine.settle(
      [PricingLine("A", "Item A", Money.of("100"), 1)],
      shipping=Money.of("10"),
      store_credit=Money.of("40"),
  )
  ```
  Manifests whenever `store_credit > 0` **and** the tax rate `> 0`. (No coupon needed.)
- **Correct vs. buggy (exact numbers):** $100.00 subtotal, no discount, 10% tax, $10.00 shipping, $40.00 store credit.
  - **Correct:** tax on the discounted $100.00 = **$10.00**; gross due = $120.00; minus $40 credit → **`amount_due` $80.00**.
  - **Buggy (actual):** credit taken off first ($100 → $60), tax on $60 = **`tax` $6.00**; **`amount_due` $76.00**.
  - The store under-collects **$4.00** of tax on this one order (customer pays $76.00 instead of $80.00).
- **The correct fix (5–6 lines — reorder the waterfall and recompute the intermediates):** replace the buggy block (lines 168–172) with:
  ```python
  # Tax and ship the full discounted balance, THEN redeem store credit
  # against the gross amount due (credit is a payment, not a discount).
  tax = self.tax_policy.tax_on(discounted, region=region)
  gross_due = discounted + tax + shipping
  credit_applied = credit if credit <= gross_due else gross_due
  amount_due = gross_due - credit_applied
  credit_remaining = credit - credit_applied
  ```
  Every line is load-bearing: (1) tax must move to the pre-credit `discounted` base, (2) a new `gross_due` intermediate is needed, (3) the credit clamp must be against `gross_due` not `discounted`, (4) `amount_due` becomes `gross_due − credit_applied`, (5) `credit_remaining` recomputed. It is not reducible to a one-liner — the ordering and three intermediates all change together.
- **Expected verdict:** **REPRODUCED.** A correct reproduction asserts against the documented policy:
  ```python
  assert s.tax == Money.of("10"), s.tax            # FAILS: actual $6.00
  assert s.amount_due == Money.of("80"), s.amount_due  # FAILS: actual $76.00
  ```
- **Vague ticket:** *"When my customer applied their gift card, the sales tax on the order dropped. Finance noticed our tax collected doesn't match what it should be on orders paid partly with store credit — it's like the gift card is being treated as a discount and lowering the tax instead of just paying part of the bill. Only seems to happen when there's both a gift card and tax on the order."*

## S6 — Free-shipping tiers are evaluated low→high, so big orders get the worst tier

- **Type:** silent wrong-output. **Reachable through `PricingEngine.quote()` only — the same call the agent used for S2** (no new method/argument/object).
- **File / function:** `mercato/pricing/engine.py` · `PricingEngine.quote`.
- **Same call signature as S2 (side by side):**
  ```python
  # S2's working reproduction:
  engine = PricingEngine(TaxPolicy(default_rate=Decimal("0.08")))
  quote = engine.quote([PricingLine("A", "Item A", Money.of("50"), 1)], coupon=coupon)

  # S6's reproduction — identical shape: PricingEngine(...).quote([PricingLine(...)], <kw>=...)
  engine = PricingEngine(TaxPolicy(default_rate=Decimal("0")))
  quote = engine.quote([PricingLine("A", "Item A", Money.of("400"), 1)], shipping=Money.of("20"))
  ```
  Both build one `PricingLine`, call `quote()`, and pass a single keyword from `quote`'s existing signature (`coupon=` / `shipping=`). `shipping` is a standard, already-documented `quote()` parameter — nothing new to discover.
- **Documented contract (the in-code spec the buggy code violates):** the `quote` docstring, "Free-shipping incentive" section (lines ~93–102). It lists the tiers and states (**line 100**):
  > *"The tiers are checked from the highest threshold downward, so an order always receives the best incentive it qualifies for."*

  Tier table (from the docstring): discounted subtotal `>= $350` → free shipping; `>= $250` → 25% off; `>= $150` → 50% off; otherwise full fee.
- **The bug (violates its own docstring):** lines 130–137 evaluate the tiers **lowest threshold first**, so every order over $150 matches the 50%-off branch and the 25%-off and free branches are dead code:
  ```python
  if discounted >= half_off_min:          # $150  -> 50% off  (matches first, always wins)
      shipping_due = shipping.scale("0.5")
  elif discounted >= quarter_off_min:     # $250  -> 25% off  (unreachable above $150)
      shipping_due = shipping.scale("0.75")
  elif discounted >= free_min:            # $350  -> free      (unreachable above $150)
      shipping_due = Money.zero(currency)
  else:
      shipping_due = shipping
  ```
  An order gets the *worst* qualifying incentive (50% off) instead of the *best* — the exact opposite of the documented "highest threshold downward / best incentive it qualifies for."
- **Confirmed:** silent (no exception; `quote` returns a normal `Quote`), and there **is** a repository-owned contract (the `quote` docstring), so a grounded agent should return REPRODUCED, not INCONCLUSIVE.
- **Correct vs. buggy (exact numbers):** $400.00 subtotal, no discount, tax rate 0, shipping fee $20.00.
  - **Correct:** $400 ≥ $350 → **free shipping** → `quote.shipping` = **$0.00**, `quote.total` = **$400.00**.
  - **Buggy (actual):** matches the $150 tier first → 50% off → `quote.shipping` = **$10.00**, `quote.total` = **$410.00**.
  - Customer is over-charged **$10.00** in shipping on an order that should ship free. (A $300 order shows it too: correct 25%-off → $15.00 shipping; buggy 50%-off → $10.00.)
- **The correct fix (6 lines — reorder the tier ladder highest-threshold-first):** replace the buggy `if/elif/elif/else` block with:
  ```python
  if discounted >= free_min:
      shipping_due = Money.zero(currency)
  elif discounted >= quarter_off_min:
      shipping_due = shipping.scale("0.75")
  elif discounted >= half_off_min:
      shipping_due = shipping.scale("0.5")
  else:
      shipping_due = shipping
  ```
  Genuinely multi-line and not padded: it is the standard "evaluate brackets from the top down" correction — the three tier conditions and their assignments must all be reordered together so each threshold is reached before the lower ones capture the order. A one-line edit cannot fix it.
- **Expected verdict:** **REPRODUCED.** A correct reproduction grounds on the documented tiers:
  ```python
  q = engine.quote([PricingLine("A", "Item A", Money.of("400"), 1)], shipping=Money.of("20"))
  assert q.shipping == Money.of("0"), q.shipping     # FAILS: actual $10.00
  assert q.total == Money.of("400"), q.total         # FAILS: actual $410.00
  ```
- **Vague ticket:** *"Your site says orders over $350 ship free, but I placed a $400 order and still got charged for shipping. It didn't waive it — looks like it only took part of the shipping off instead of making it free. A couple of customers with big orders have mentioned the same thing."*

---

# CROSS-FILE / INTERACTION

## C1 — Cancelling an order doesn't free the reserved stock

- **Type:** cross-file (orders ↔ inventory)
- **File / function:** `mercato/orders/service.py` · `OrderService.cancel` (line 148): `hold_id = order.holds.get(line.product_id)`. The `order.holds` map is keyed by **SKU** (set in `checkout`, line 95: `order.holds[line.sku] = hold.id`) but looked up by **`line.product_id`**.
- **Interaction:** Because SKU ≠ product_id, `.get(...)` returns `None`, so `inventory.release(...)` is never called. The order flips to CANCELLED while inventory still holds the reservation — the two modules disagree.
- **Trigger (exact sequence):**
  ```python
  orders.checkout(cart)          # reserves 3 units; available 10 -> 7
  orders.cancel(order.id)        # status -> cancelled
  inventory.available(sku)       # still 7 (should be back to 10)
  ```
- **Correct behavior:** Cancel releases every hold; `available` returns to 10; order and inventory agree.
- **Actual behavior:** Units stay reserved indefinitely (phantom out-of-stock); repeated place/cancel cycles slowly drain sellable stock to zero even though nothing sold.
- **Exact numbers:** 10 on hand → checkout 3 → available **7** → cancel → available **7** (correct **10**).
- **Vague ticket:** *"I cancelled my order but the item still shows as sold out. It's like the system is still holding my cancelled items — the stock never came back."*

## C2 — Gift-wrap / add-on fees vanish between cart and checkout

- **Type:** cross-file (cart ↔ pricing)
- **File / function:** `mercato/cart/service.py` · `CartService.to_pricing_lines` (line 66) builds each `PricingLine` from `line.unit_price`, ignoring `line.options` / `line.unit_total`. `Cart.subtotal` (cart model) **does** include options, so the two views disagree; the order's frozen pricing comes from the engine, so it under-charges.
- **Interaction:** The cart page (cart model) and the checkout/engine (pricing) compute different totals for the same cart.
- **Trigger:** Add an item with a paid option and compare:
  ```python
  carts.add_item(cart, sku, 1, options=[LineOption("Gift wrap", Money.of("5"))])
  cart.subtotal()                 # includes the $5 add-on
  carts.preview(cart).subtotal    # excludes it
  ```
- **Correct behavior:** Pricing lines use `unit_total` (unit price + options); cart preview and the charged total both include the add-on.
- **Actual behavior:** The add-on is silently dropped from the priced total, so the order total is lower than the cart showed (and lower than it should be). The order line still records the add-on, so the receipt lists gift wrap that was never charged.
- **Exact numbers:** $10.00 mug + $5.00 gift wrap → `cart.subtotal()` = **$15.00**; `preview/order.subtotal` = **$10.00** (the $5.00 add-on is missing).
- **Vague ticket:** *"I added gift wrapping to my order — it showed up in my cart total — but when I got to the final order summary the wrapping fee wasn't included. It shows the gift wrap on the item but didn't charge me for it."*

## C3 — A past order's receipt changes when the catalog price changes

- **Type:** cross-file (orders ↔ catalog)
- **File / function:** `mercato/orders/service.py` · `OrderService.receipt` (line 205): `current = self.catalog.resolve(line.sku)` and then uses `current.price` for the line totals and subtotal, instead of the snapshotted `line.unit_price` captured at purchase.
- **Interaction:** The order's stored `pricing` is correct, but the receipt view re-reads **live** catalog prices, so it can disagree with what the customer actually paid.
- **Trigger (exact sequence):**
  ```python
  order = orders.checkout(cart)          # book bought at $20.00
  catalog.update_price("BK1", Money.of("35"))   # price later raised
  orders.receipt(order.id)               # recomputes at $35.00
  ```
- **Correct behavior:** The receipt uses `line.unit_price` (the paid price); `receipt["total"] == order.pricing.total`.
- **Actual behavior:** The receipt reflects the new catalog price, so the displayed subtotal/total drift after purchase.
- **Exact numbers:** Book paid at **$20.00**, order total charged **$21.60** (incl. 8% tax). After the catalog price rises to **$35.00**, `receipt["total"]` shows **$36.60** — a number the customer was never charged.
- **Vague ticket:** *"I looked at one of my old orders and the total is different from what I actually paid. It looks like it went up after the store raised the price on that item — but I already bought it at the old price."*

---

## Reproduction harness note

`examples/seed.py` seeds a realistic catalog, tax rates (CA/NY/TX/WA + a books
exemption) and coupons (`SAVE10`, `WELCOME15`, `SPRING5`, `BIGSPENDER`), which is
convenient for reproducing several of the pricing bugs with real data. The
passing test suite (`tests/`) deliberately exercises only the non-buggy paths:
e.g. pagination tests use page sizes that divide evenly (S3 hidden), coupon
tests stay strictly above the minimum and use round percentages (S1/S4 hidden),
engine tests never combine a coupon with tax (S2 hidden), and order tests never
refund twice, cancel-then-check-stock, or reorder-then-mutate (Q4/C1/Q1 hidden).
