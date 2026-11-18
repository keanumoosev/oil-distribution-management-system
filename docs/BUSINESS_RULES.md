# Business Rules

Two parts: (A) the eight rules written in `docs/AGENTS.md`, each checked against the code; (B) the rules the code actually enforces today.

Status marks: ✅ enforced, ⚠️ partly enforced, ❌ not enforced.

---

## A. Declared rules vs. implementation

| # | Rule (from `docs/AGENTS.md`) | Status | What the code does |
|---|------------------------------|:------:|--------------------|
| 1 | Every customer belongs to the company | ⚠️ | True only implicitly: there is one database and no tenant concept. Nothing models or enforces "the company". |
| 2 | Every customer has a primary assigned courier | ❌ | `customers` has no courier field. Customers can be created with no courier at all. |
| 3 | Orders inherit the customer's assigned courier | ❌ | Orders have no courier. The delivery row is created at confirm with `courier_id = NULL` and is never updated. |
| 4 | Only authorized administrators can reassign customers | ❌ | No reassignment operation exists to protect. |
| 5 | Couriers cannot take unauthorized orders | ❌ | Any courier can read every order (`GET /orders`) and deliver any dispatched order (`POST /orders/{id}/deliver`). Only the order status is checked. |
| 6 | Assignment history must be preserved | ❌ | No assignment data and no history table. |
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

## C. Open questions that the rules do not answer

These need an owner decision before any assignment feature is designed. See `DEVELOPMENT_ROADMAP.md`.

1. Does "belongs to the company" mean only that no individual (courier or employee) owns a customer, i.e. a courier leaving does not take customers with them? (This document assumes yes.)
2. Can a customer exist temporarily with no courier, or must one be assigned at creation?
3. When a customer is reassigned, do existing open orders keep the old courier or move to the new one?
4. May an admin override the inherited courier for a single order, and should that be logged?
5. May an employee (not only an admin) create customers? Today anyone logged in can.
6. May couriers see unassigned or other couriers' orders at all?
