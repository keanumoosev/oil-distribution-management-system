# Business Rules

Two parts: (A) the eight rules written in `docs/AGENTS.md`, each checked against the code; (B) the rules the code actually enforces today.

Status marks: ✅ enforced, ⚠️ partly enforced, ❌ not enforced.

---

## A. Declared rules vs. implementation

| # | Rule (from `docs/AGENTS.md`) | Status | What the code does |
|---|------------------------------|:------:|--------------------|
| 1 | Every customer belongs to the company | ⚠️ | True only implicitly: there is one database and no tenant concept. Nothing models or enforces "the company". |
| 2 | Every customer has a primary assigned courier | ✅ | Step 3: a courier's new customer is theirs; admin/employee must name a courier. |
| 3 | Orders inherit the customer's assigned courier | ✅ | Step 3: `orders.courier_id` copied from the customer (admin may override, logged). |
| 4 | Only authorized administrators can reassign customers | ✅ | Step 3: `PUT /customers/{id}/courier` is admin-only. |
| 5 | Couriers cannot take unauthorized orders | ✅ | Step 3: couriers see and act only on their own orders; another courier's order moves only through a handover the receiver accepts. |
| 6 | Assignment history must be preserved | ✅ | Step 3: `customer_courier_history` and `order_events`. |
| 7 | Administrators can access all authorized business records | ✅ | `require_role` always lets `admin` through, and no route restricts admin. |
| 8 | Inventory changes must be recorded | ⚠️ | Physical stock changes (dispatch, manual adjustment, opening stock) write `stock_movements`. Reservation and release do not. Excel-import movements have no user. |

Detailed notes on rules 5 and 8:

**Rule 5 in practice.** A courier token can: list all orders with customer name / phone / address, and deliver any order in `dispatched` status regardless of who is meant to deliver it. The courier screen narrows the list to `dispatched` orders in the browser; calling the API directly bypasses that.

**Rule 8 in practice.**

| Event | Changes | Recorded in `stock_movements` |
|-------|---------|:-----------------------------:|
| Opening stock (seed) | physical + | ✅ |
| Opening stock (Excel import, new inventory row only) | physical + | ⚠️ no user; skipped if the row already exists |
| Manual adjustment (`POST /inventory/adjust`) | physical ± | ✅ (reason truncation risk, see ARCHITECTURE.md I2) |
| Order confirm | reserved + | ❌ |
| Order cancel (service only, no route) | reserved − | ❌ |
| Order dispatch | physical −, reserved − | ✅ |
| Order deliver | none | n/a |

---

## B. Rules the code enforces today

### Roles
- Roles: `admin`, `employee`, `courier`. Default role for a new user object is `employee`.
- `admin` passes every `require_role` check.
- Inactive users cannot use the API (HTTP 400 on any authenticated request).

### Orders
1. **Creation** (admin, employee): the order is a draft; the order number is generated; each item's `unit_price` is copied from the product's current `base_price`; the same product cannot appear twice (HTTP 400); an unknown product is HTTP 404; item `quantity` must be greater than 0. Nothing validates the customer or location, and an empty item list is accepted.
2. **Confirm** (admin, employee): only `draft` orders. Each item needs an inventory row at the order's source location and `available_quantity >= quantity` (no admin override). Confirming reserves stock and creates a `pending` delivery.
3. **Dispatch** (admin, employee): only `confirmed` orders. Releases the reservation and deducts physical stock, writes one movement per item (`reason = "dispatch"`, `reference_id = order id`, `created_by` = acting user), sets the delivery to `in_transit`.
4. **Deliver** (admin, courier): only `dispatched` orders. Sets order and delivery to `delivered`. No stock effect, no courier or timestamp recorded.
5. **Cancel**: implemented in the service (not allowed once dispatched or delivered; releases reservations if confirmed) but **no API route calls it**, so it cannot be used.
6. State transitions are strictly linear; no skipping, no reversal.

### Inventory
- Stock is tracked per location and product (unique pair).
- `available_quantity = physical_quantity - reserved_quantity` (computed, not stored).
- With the Alembic migration applied, the database refuses negative physical or reserved stock and reserved > physical.
- Manual adjustment (admin, employee) creates the inventory row if missing, adds the signed delta, and writes a movement. The route does not lock rows, reject a zero delta, or check against reserved stock; those cases fail through the database constraint as HTTP 500, or succeed silently when the constraints are absent.

### Catalogue and locations
- SKU is unique; duplicate SKU on create is HTTP 400.
- Product listing returns active products only, page size at most 100.
- Locations list active only; only admin creates locations.
- No update, deactivate, or delete operation exists for products, locations, customers, or users.

### Pricing
- Price is fixed at draft creation. Later changes to `base_price` (including Excel re-import) do not affect existing orders.
- No discounts, taxes, or customer-specific prices exist.

### Excel import
- Parses free-form price-list sheets: a single text cell is treated as a category header; a row with a price (last numeric cell, optional "AZN") is a product; size is parsed into capacity plus `L` or `KG` (millilitres converted to litres); viscosity is extracted by regex; package type is guessed (`Metal`, `Drum`, default `Plastic`).
- Runs as a dry run unless `--commit` is passed. Existing products (matched by SKU) get name and price updated.
- Defect: the SKU includes Python's per-process `hash()`, so a second import of the same file normally produces new SKUs and therefore duplicate products.

---

## C. Decisions (owner, 2026-12-20)

How the business works: a customer phones **their own courier** and orders. The courier writes the order down,
confirms it, and loads the goods at the warehouse himself; a warehouse worker notes the load on a clipboard. The admin
wants to see and control all of this. The app replaces the courier's paper notebook and the warehouse clipboard.

1. Customers belong to the company; each is owned by one courier. Couriers do not give each other customers.
2. A customer always has a courier: a courier's new customer is assigned to them; admin/employee must name one.
3. Reassigning a customer is admin-only and rare (for example a courier leaving). Open orders stay with the courier who
   took them; only new orders go to the new courier.
4. An admin may move a single order to another courier; it is logged (`courier_changed`).
5. Couriers create customers (for themselves) and orders (for their own customers), confirm, load (`dispatch`) and deliver them.
6. Couriers see only their own customers and orders. A busy courier can **hand over** an order that is not loaded yet to
   a named colleague or to any courier; it moves only when another courier accepts. The customer stays with the original courier.
7. A warehouse worker (employee/admin) records `check-load` on a loaded order instead of the clipboard. It does not block the courier.
8. Every order action is written to `order_events` (who, when, status before/after, note).
9. GPS: not decided; not part of Step 3.

### Former open questions (answered above)

These need an owner decision before any assignment feature is designed. See `DEVELOPMENT_ROADMAP.md`.

1. Does "belongs to the company" mean only that no individual (courier or employee) owns a customer, i.e. a courier leaving does not take customers with them? (This document assumes yes.)
2. Can a customer exist temporarily with no courier, or must one be assigned at creation?
3. When a customer is reassigned, do existing open orders keep the old courier or move to the new one?
4. May an admin override the inherited courier for a single order, and should that be logged?
5. May an employee (not only an admin) create customers? Today anyone logged in can.
6. May couriers see unassigned or other couriers' orders at all?
