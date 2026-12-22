# API Documentation

Documents the routes that exist in `backend/app/api/v1/` as of 2026-11-18. Nothing here is planned; routes that do not exist are listed at the end.

- Base path: `/api/v1`. Interactive docs from FastAPI: `/docs`, `/redoc`; schema at `/api/v1/openapi.json`.
- Format: JSON, except login which is `application/x-www-form-urlencoded`.
- Auth: `Authorization: Bearer <token>`.
- Permissions below are what the code **actually enforces**. "Any user" means any logged-in role, including `courier`.
- Status marks: ✅ works as intended, ⚠️ works with a defect noted.

---

## 1. Conventions

### Common errors

| Status | When |
|--------|------|
| 401 | No token (`Not authenticated`); wrong login credentials; invalid, expired or forged token, or token of a deleted or inactive user (`Could not validate credentials`). Always with `WWW-Authenticate: Bearer`. |
| 403 | Role not allowed (`Not enough permissions to perform this operation`) |
| 404 | Order / product not found |
| 400 | Business-rule failure (message in `detail`) |
| 422 | Request body or parameter fails Pydantic validation |
| 409 | Stock data is inconsistent with the request (order cancel) |
| 500 | Unhandled database errors (for example a constraint violation) |

All errors use FastAPI's `{"detail": "..."}` shape.

### Roles
`admin` passes every role check. For other roles, only the routes below that list them.

---

## 2. Root

| Method | Path | Auth | Response |
|--------|------|------|----------|
| GET | `/` (not under `/api/v1`) | none | `{"message": "...", "docs": "/docs"}` |

---

## 3. Authentication: `/api/v1/auth`

### `POST /auth/login`  ✅ ⚠️
Public. Form fields: `username` (the email), `password`.
Response `200`: `{"access_token": "<jwt>", "token_type": "bearer"}`.
Failure `401`: `Incorrect email or password`.
Token: HS256, claims `sub` (user id) and `exp` (8 days). Passwords are verified with bcrypt only (the SHA-256 seed fallback was removed in Step 2b; convert old seed users with `scripts/rehash_seed_users.py`).

### `GET /auth/me`  ✅
Any user. Response: `id`, `email`, `full_name`, `role`, `is_active`, `created_at`.

---

## 4. Products: `/api/v1/products`

### `GET /products`  ✅
Any logged-in user (`401` without a token).
Query: `skip` (default 0), `limit` (default 50, max 100), `search` (name or SKU, case-insensitive substring), `brand` (case-insensitive exact), `category` (case-insensitive exact).
Returns active products only. Item fields: `id, sku, name, brand, category, viscosity_grade, package_type, unit_capacity, unit_of_measure, base_price, is_active, created_at`.

### `POST /products`  ✅
`admin`, `employee`. Body: `sku, name, brand, category, viscosity_grade?, package_type?, unit_capacity, unit_of_measure="L", base_price, is_active=true`.
`201` with the created product. `400` if the SKU already exists.

---

## 5. Locations: `/api/v1/locations`

### `GET /locations`  ✅
Any user. Active locations only. Fields: `id, name, region, address, latitude?, longitude?, is_active, created_at`.

### `POST /locations`  ✅
`admin` only. Body: `name, region, address, latitude?, longitude?, is_active=true`. `201` with the created location.

---

## 6. Inventory: `/api/v1/inventory`

### `GET /inventory`  ✅
Any user. Query: `location_id?`. Unpaginated. Each item: `id, location_id, product_id, physical_quantity, reserved_quantity, available_quantity, product{...}, location{...}`.

### `POST /inventory/adjust`  ✅
`admin`, `employee`. Body: `location_id, product_id, quantity_delta (int, not 0), reason (1-30 characters, trimmed)`.
Locks the inventory row, creates it if missing (only for a positive delta), adds `quantity_delta` to physical stock, and writes a `stock_movements` row with reason `manual_adjustment: <reason>`.
Response `200`: `{"message": "Stock adjusted successfully", "new_physical_quantity": <int>}`.
Errors: `400` zero delta, deducting from a missing inventory row, or physical stock would drop below the reserved amount; `404` unknown location or product; `422` empty or too-long reason.

---

## 7. Customers: `/api/v1/customers`

### `GET /customers`  ✅
Staff see all customers; couriers see only their own. Unpaginated. Fields: `id, name, phone, address, latitude?, longitude?, courier_id?, created_at`.

### `PUT /customers/{id}/courier`  ✅ (Step 3)
`admin` only. Body: `{ "courier_id": "uuid", "note": "optional, max 200" }`. Closes the current assignment and opens a new one in the history. Open orders keep their courier. Errors: `400` not an active courier or same courier; `404` customer not found.

### `GET /customers/{id}/history`  ✅ (Step 3)
`admin`, `employee`. Every assignment, oldest first: `id, customer_id, courier_id, assigned_by_id?, note?, assigned_at, ended_at?` (`ended_at` null = current).

### `PUT /customers/{id}`  ✅ (course CRUD)
Partial update of `name`, `phone`, `address`, `latitude`, `longitude` (send only what changes; values are trimmed; blank values and an empty body give `422`). Staff may edit any customer; a courier only their own (anyone else's answers `404`).

### `DELETE /customers/{id}`  ✅ (course CRUD)
Admin, or the owning courier. Returns `204`. A customer who has any orders is **kept**: `409 Customer has N order(s) and cannot be deleted`. Employees get `403`. The customer's courier-history rows are removed with the customer.

### `POST /customers`  ✅
Any logged-in user. Couriers: the customer becomes theirs (`courier_id` may be omitted; another courier's id gives `403`). `admin`/`employee`: `courier_id` is required (`422` if missing, `400` if not an active courier). A history row is written. Body: `name, phone, address, latitude?, longitude?`. Returns `200` with the created customer (not 201). No duplicate check, no coordinate range check.

---

## 7b. Audit log: `/api/v1/audit-log`

### `GET /audit-log`  ✅ (admin only; others 403, no token 401)
Query: `search` (summary, e-mail, entity id or path), `entity_type`, `action`, `date_from`, `date_to` (inclusive, `YYYY-MM-DD`), `skip` (default 0), `limit` (default 50, max 200).
Response: `{"total": 123, "items": [...]}`, newest first. Each item: `id, created_at, actor_id, actor_email, action, entity_type, entity_id, summary, details, method, path, status_code, ip`.
`details` for an update is `{"field": {"old": ..., "new": ...}}`. Passwords, tokens and request bodies are never stored.

## 8. Orders: `/api/v1/orders`

### Order object (`OrderResponse`)
```
id, order_number, customer_id, source_location_id, created_by_id,
status (draft | confirmed | allocated | dispatched | delivered | cancelled),
courier_id?, created_at, updated_at,
items: [ { id, product_id, quantity, unit_price, product{...} } ],
customer: { id, name, phone, address, latitude?, longitude?, created_at }
```
`courier_id` is the courier responsible for the order. The response does not include the delivery.

### `GET /orders`  ✅
Staff see all orders (optional query `courier_id`); couriers see only orders where they are the courier. Newest first, unpaginated.

**Couriers and other couriers' orders:** every single-order route below answers `404 Order not found` when a courier is not the order's courier.

### `POST /orders`  ✅
Any role. Couriers only for their own customers (`403` otherwise). The order inherits the customer's courier; the optional `courier_id` chooses another courier and is **admin only** (`403` for others). Body:
```json
{ "customer_id": "uuid", "source_location_id": "uuid",
  "items": [ { "product_id": "uuid", "quantity": 2 } ],
  "courier_id": "uuid (optional, admin only)" }
```
Creates a `draft`. Returns `200`. Everything is validated before anything is written. Errors: `400` duplicate product in the items; `404` customer, location or product not found; `422` empty `items` list or quantity not greater than 0.

### `POST /orders/{order_id}/confirm`  ✅
`admin`, `employee`, or the order's courier. Order must be `draft` (`400` otherwise). Needs an inventory row at the source location (`400` if missing) and `available_quantity >= quantity` (`400 Insufficient stock...`). Reserves stock, sets `confirmed`, creates a `pending` delivery without courier. `404` if the order does not exist.

### `POST /orders/{order_id}/dispatch`  ✅
"Loaded": the courier takes the goods. `admin`, `employee`, or the order's courier. Order must be `confirmed` (`400` otherwise). Releases the reservation, deducts physical stock, writes a `dispatch` stock movement per item, sets delivery `in_transit` (with `dispatched_at`) and order `dispatched`. A pending handover is cancelled. `409` if the inventory row is missing or inconsistent.

### `POST /orders/{order_id}/cancel`  ✅
`admin`, `employee`, or the order's courier. Allowed for `draft` and `confirmed` orders; a pending handover is cancelled; a confirmed order's stock reservation is released and its delivery set to `cancelled`. Errors: `400` already cancelled, or dispatched/delivered; `404` order not found; `409` the reservation cannot be released because the inventory row is missing or holds less than the order reserved (nothing is changed).

### `POST /orders/{order_id}/deliver`  ✅
`admin` or the order's courier. Order must be `dispatched` (`400` otherwise). Sets order and delivery to `delivered` (with `delivered_at`).

### `POST /orders/{order_id}/check-load`  ✅ (Step 3)
`admin`, `employee`. Body (optional): `{ "note": "max 200" }`. Records that a warehouse worker checked what the courier loaded (event `load_checked`). Order must be `dispatched` or `delivered` (`400`). Does not change the status.

### `PUT /orders/{order_id}/courier`  ✅ (Step 3)
`admin` only. Body: `{ "courier_id": "uuid", "note": "optional" }`. Moves one order to another courier (event `courier_changed`). `400` for finished orders, the same courier, or a user who is not an active courier.

### `GET /orders/{order_id}/events`  ✅ (Step 3)
Staff, or the order's courier. Every action on the order, oldest first: `id, order_id, actor_id?, actor{id, full_name}?, action, from_status?, to_status?, note?, created_at`.

### Handovers (Step 3)
A courier can hand an order that is **not loaded yet** (`draft` / `confirmed`) to a colleague. The order moves only when a courier accepts; the customer stays with the original courier. One pending handover per order.

| Method | Path | Who | Notes |
|--------|------|-----|-------|
| POST | `/orders/{id}/handover` | the order's courier, `admin` | Body `{ "to_courier_id": "uuid or omit for any courier", "note": "optional" }`. `400` loaded/finished order or bad target; `409` already pending |
| GET | `/orders/handovers` | any | Pending only. Couriers: offers to them, open offers, and their own offers. Staff: all. Each item includes the full `order` |
| POST | `/orders/handovers/{handover_id}/accept` | a courier (named target, or anyone for an open offer) | Order and delivery move to the acceptor. `400` own offer or not pending; `404` offered to someone else; `409` order changed meanwhile |
| POST | `/orders/handovers/{handover_id}/decline` | the named target courier | `403` otherwise |
| POST | `/orders/handovers/{handover_id}/withdraw` | the offering courier, `admin` | `403` otherwise |

Handover response: `id, order_id, from_courier_id, to_courier_id?, status, note?, created_at, resolved_at?, order{...}`.

All three action routes lock the order row for the duration of the request, so concurrent calls on the same order are serialized and the second one fails the status check.

---

## 8b. Users: `/api/v1/users`

### `GET /users/couriers`  ✅ (Step 3)
Any logged-in user. Active couriers only: `[{ "id", "full_name" }]` (for choosing a courier or a handover target).

---

## 9. Not implemented

| Capability | Note |
|------------|------|
| Get one order (`GET /orders/{id}`) | not present |
| Update or delete orders, products, locations (customers: done) | not present |
| Delivery status updates (picked up, failed, returned) | not present (Step 4) |
| Frontend screens for Step 3 (courier order entry, handovers, admin history views) | not present (API only) |
| User management: create, edit, deactivate users, change password | not present (a `UserCreate` schema exists but is unused) |
| Stock movement history listing | not present (rows are written, never exposed) |
| GPS position endpoints | not present |
| Excel import over HTTP | not present; CLI only (`backend/scripts/import_excel.py`) |
| Pagination for orders, customers, inventory | not present (only products paginate) |
