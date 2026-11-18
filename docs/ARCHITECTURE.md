# Architecture

Describes the system as implemented on 2026-11-18. Planned work is in `DEVELOPMENT_ROADMAP.md`. Status marks: ✅ implemented, ⚠️ partial / defective, ❌ not implemented.

---

## 1. System context

```
 Browser (office)            Browser (courier, phone)
   React SPA  ──────────────────────┐
   /  /inventory /orders            │   Axios, JWT in localStorage
   /customers /map  /courier        │
                                    ▼
                      FastAPI  (/api/v1/...)
                      routers → deps (auth, roles) → services → SQLAlchemy
                                    │
                                    ▼
                           PostgreSQL 15 (UUID keys)
```

- One backend, one database, one frontend. No queue, cache, worker, or external service.
- The only outbound dependency from the browser is OpenStreetMap tile loading.

## 2. Backend structure

| Layer | Files | Responsibility |
|-------|-------|----------------|
| Entry | `app/main.py` | App, CORS, router mounting under `/api/v1/*` |
| Dependencies | `app/api/deps.py` | `get_db`, `get_current_user`, `require_role([...])` |
| Routers | `app/api/v1/*.py` | HTTP layer, permission declaration |
| Services | `services/order_service.py` | Order state machine, stock reservation / deduction (used by routes) |
| Services | `services/inventory_service.py` | Safe stock adjustment with row lock (**not used by any route**) |
| Services | `services/excel_importer.py` | Price-list parsing and import (CLI only) |
| Models | `models/models.py` | All tables and enums in one file |
| Schemas | `schemas/schemas.py` | Pydantic v2 request / response models |
| Core | `core/config.py`, `core/security.py` | Settings, JWT, bcrypt |

Business logic is split inconsistently: order operations live in a service, but customer creation, product creation, and stock adjustment are written directly inside the route functions.

## 3. Authentication and authorization (as built)

1. `POST /auth/login` checks email and password, returns a JWT whose only claim is `sub` (user id) plus `exp` (8 days).
2. `get_current_user` decodes the token and loads the user from the database on every request. The role is read from the database, not from the token. Inactive users are rejected.
3. `require_role([...])` allows the listed roles **and always allows `admin`**.
4. Routes that use only `get_current_user` accept **any** logged-in role, including couriers.
5. Frontend `ProtectedRoute` hides pages by role. This is cosmetic; the real enforcement is only what the API does.

Permission matrix as implemented:

| Route group | admin | employee | courier |
|-------------|:----:|:--------:|:-------:|
| `GET /products` | ✅ | ✅ | ✅ (and anonymous: no auth at all) |
| `POST /products` | ✅ | ✅ | ❌ |
| `GET /locations` | ✅ | ✅ | ✅ |
| `POST /locations` | ✅ | ❌ | ❌ |
| `GET /inventory` | ✅ | ✅ | ✅ |
| `POST /inventory/adjust` | ✅ | ✅ | ❌ |
| `GET /customers` | ✅ | ✅ | ✅ |
| `POST /customers` | ✅ | ✅ | ✅ |
| `GET /orders` | ✅ all | ✅ all | ✅ **all** |
| `POST /orders`, `/confirm`, `/dispatch` | ✅ | ✅ | ❌ |
| `POST /orders/{id}/deliver` | ✅ | ❌ | ✅ **any order** |

## 4. Order lifecycle (as built)

```
draft ──confirm──▶ confirmed ──dispatch──▶ dispatched ──deliver──▶ delivered
  │                    │
  └── (cancel: service method exists, no API route) ──▶ cancelled
```

| Step | Order status | Stock effect | Delivery row |
|------|--------------|--------------|--------------|
| Create | `draft` | none; unit price copied from `products.base_price` | none |
| Confirm | `confirmed` | `reserved_quantity += qty` (fails if available < qty) | created, `pending`, `courier_id = NULL` |
| Dispatch | `dispatched` | `reserved -= qty`, `physical -= qty`, one `stock_movements` row per item | `in_transit` |
| Deliver | `delivered` | none | `delivered` |

Enum values `ALLOCATED` (order) and `ASSIGNED`, `PICKED_UP`, `FAILED`, `RETURNED_PENDING_INSPECTION` (delivery) are defined but never referenced by any logic.

Concurrency: confirm, dispatch, cancel, and deliver lock the order row with `FOR UPDATE`; confirm and dispatch also lock each inventory row. This prevents double-dispatch and over-reservation on a single database. Items are locked in relationship order, so two orders containing the same products in different orders could in theory deadlock (PostgreSQL would abort one).

## 5. Frontend structure

| Route | Roles allowed (UI) | Page |
|-------|--------------------|------|
| `/login` | public | Login form |
| `/` | admin, employee | Dashboard: inventory count and low-stock list (available < 10, hard-coded) |
| `/inventory` | admin, employee | Read-only stock table ("Adjust Stock" button has no handler) |
| `/orders` | admin, employee | Order table with Confirm / Dispatch buttons and a "Create Sample Order" button that always orders 2 units of the first inventory row for the first customer |
| `/customers` | admin, employee | Read-only customer table |
| `/map` | admin, employee | Leaflet map of warehouses and customers from stored coordinates |
| `/courier` | courier, admin | Lists orders with status `dispatched` (filtered in the browser), "Mark as Delivered" |

State: `AuthContext` holds the user, token in `localStorage`. Axios attaches the token and clears it on HTTP 401 only.

## 6. Architectural problems

Ordered by relevance to the three areas you asked about, then other findings. Each item cites where it can be verified.

### 6.1 Customer ownership

| # | Problem | Evidence |
|---|---------|----------|
| C1 | **No courier relationship on customers.** Business rule 2 ("every customer has a primary assigned courier") has no column, table, or endpoint. | `Customer` model has only name, phone, address, lat, long, created_at |
| C2 | **No assignment history.** Rule 6 has no table. Even if a column were added, overwriting it would lose history. | no model for assignments |
| C3 | **No reassignment path and no admin-only guard.** Rule 4 cannot be enforced because the operation does not exist. | `customers.py` has only list and create |
| C4 | **"Belongs to the company" is implicit, not modelled.** There is no company or tenant entity; ownership holds only because the whole database is single-tenant. Acceptable for one company, but not a stated, enforced rule. | no `company_id` anywhere |
| C5 | **Any authenticated user, including couriers, can list all customers and create customers.** Customers hold phone numbers and addresses. | `customers.py` uses `get_current_user` only |
| C6 | No customer update, deactivate, or delete. No created-by, no duplicate detection on phone. Coordinates are not range-validated. | `CustomerBase` schema has plain `float` |

### 6.2 Courier assignment

| # | Problem | Evidence |
|---|---------|----------|
| A1 | **Orders never get a courier.** Rule 3 (inherit customer's courier) is not implemented. `Order` has no courier field. | `order_service.create_draft_order` |
| A2 | **`deliveries.courier_id` is never written.** The delivery row is created at confirm with no courier and stays that way through delivery. `assigned_at`, `dispatched_at`, `delivered_at` are also never set. | `order_service.confirm_order` creates `Delivery(order_id, status=PENDING)` only |
| A3 | **Dispatch does not assign a courier.** An office user dispatches without choosing anyone. `project_status.md` says Phase 7 includes "Courier Assignment"; the code does not. | `dispatch_order` |
| A4 | **Delivery cardinality is ambiguous.** `Order.deliveries` is a list (one-to-many) but all code uses `.first()` and nothing prevents a second row. | `models.py`, `order_service.py` |
| A5 | **Courier and delivery data are invisible to the API.** `OrderResponse` has no delivery or courier fields. | `schemas.py` |
| A6 | **No way to list "my deliveries".** The courier page calls `GET /orders` and filters on `status == 'dispatched'` in JavaScript. | `CourierApp.tsx` |

### 6.3 Order permissions

| # | Problem | Severity | Evidence |
|---|---------|----------|----------|
| O1 | **Any courier can mark any dispatched order delivered.** Rule 5 ("couriers cannot take unauthorized orders") is not enforced; there is no assigned-courier check. | High | `deliver_order` checks status only; route allows `COURIER` |
| O2 | **Couriers can read every order,** including all customers' names, phones, addresses and item prices, via `GET /orders`. The "dispatched only" restriction is a browser filter, not a permission. | High | `orders.py` `list_orders` returns `db.query(Order).all()` |
| O3 | **No record of who delivered.** `delivered_at` is not set and no user id is stored on delivery. | Medium | `deliver_order` |
| O4 | **Courier login lands on a forbidden page.** Login always navigates to `/`, which allows only admin / employee, so couriers see "Unauthorized" until they type `/courier`. | Medium (UX) | `Login.tsx`, `App.tsx` |
| O5 | **No cancel route,** though the service method exists. Draft and confirmed orders cannot be cancelled through the API. The method also assumes an inventory row exists when releasing reservations. | Medium | `order_service.cancel_order` has no caller |
| O6 | **Employees are unscoped:** any employee can create, confirm, and dispatch any order from any warehouse. No per-location or per-employee limit. | Low to Medium | `orders.py` |
| O7 | **`require_role` always lets admin through,** which matches rule 7 but means admin bypasses every future per-resource check unless written explicitly. | Note | `deps.py` |
| O8 | **Draft orders accept bad input:** unknown customer or location ids reach the database and fail as HTTP 500 instead of 404 / 422; an order with zero items can be created, confirmed, and dispatched. | Medium | `create_draft_order`, `OrderCreate` has no `min_length` |
| O9 | **Order number is `ORD-<epoch seconds>-<4 hex chars>`.** Two orders in the same second have a small but real collision chance, which would fail on the unique index. | Low | `generate_order_number` |
| O10 | **Order list is unpaginated** and lazy-loads items, products and customers per order. | Low | `list_orders` |

### 6.4 Inventory integrity (business rule 8)

| # | Problem | Evidence |
|---|---------|----------|
| I1 | `POST /inventory/adjust` is written inline and **bypasses `InventoryService`**: no row lock, no zero-delta check, no "would go below reserved" check. A bad adjustment relies on the DB check constraint and returns HTTP 500. | `inventory.py` vs `inventory_service.py` |
| I2 | The adjust route stores `reason` as `"manual_adjustment: <text>"` in a `String(50)` column, so a reason longer than 31 characters fails at the database. | `StockMovement.reason` is `String(50)` |
| I3 | `StockAdjustmentRequest` says "must not be 0" in its description but has no validator. | `schemas.py` |
| I4 | **Reservation and release are not recorded as movements.** Only physical changes are logged; confirm and cancel change `reserved_quantity` with no audit row. | `confirm_order`, `cancel_order` |
| I5 | Excel import logs opening stock only when it creates a new inventory row, with no `created_by`; price and name updates of existing products are not logged anywhere. | `commit_import` |
| I6 | `stock_movements.reference_id` is a free string, not a foreign key. | `StockMovement` |

### 6.5 Authentication and security

| # | Problem | Evidence |
|---|---------|----------|
| S1 | **`GET /products` requires no login.** Catalogue and base prices are public. | `products.py` `list_products` has no user dependency |
| S2 | **Login accepts unsalted SHA-256 hashes** as a fallback, and swallows all exceptions from the bcrypt check. | `auth.py` |
| S3 | **Default `SECRET_KEY` is a hard-coded string** in `config.py`; `docker-compose.yml` does not set one. Anyone who knows it can forge admin tokens. | `config.py` |
| S4 | **Credentials in source:** `scripts/update_admin.py` hard-codes an admin email and password; seed and setup scripts hard-code default accounts (`admin@company.az`, `samir@courier.az`). | `backend/scripts/` |
| S5 | JWT lifetime is 8 days, with no refresh or revocation. Invalid tokens return 403, missing tokens 401; the frontend only reacts to 401. | `config.py`, `deps.py`, `api.ts` |
| S6 | CORS is `allow_origins=["*"]` with `allow_credentials=True`. Token is kept in `localStorage`. | `main.py`, `AuthContext.tsx` |
| S7 | No login rate limiting, no password change, no user-management API. | not present |

### 6.6 Deployment and configuration

| # | Problem | Evidence |
|---|---------|----------|
| D1 | **Compose and settings disagree.** Compose sets `DATABASE_URL` with user `admin` / db `engine_oil_logistics`; `Settings` reads `SQLALCHEMY_DATABASE_URI` (default user `oil_admin`, db `oil_logistics`, host `localhost`). The containerized backend ignores the compose variable. | `docker-compose.yml`, `config.py` |
| D2 | **Driver mismatch.** The URI uses `postgresql+psycopg` (psycopg 3); `requirements.txt` lists `psycopg2-binary`. | `config.py`, `requirements.txt` |
| D3 | **`pandas` is imported** by the importer and two scripts but is not in `requirements.txt`. | `excel_importer.py` |
| D4 | **`setup_docker_db.py` uses `create_all()`,** which builds tables from `models.py`. The inventory check constraints exist only in the Alembic migration, so a database created this way has none of them, although the code comments rely on them. | `setup_docker_db.py`, `b87a3fb3a072` |
| D5 | Frontend API base URL is hard-coded to `http://localhost:8000` in two places. | `api.ts`, `Login.tsx` |
| D6 | Dockerfile uses Python 3.11; cached bytecode shows development on 3.14. Compose uses no healthcheck, no migration step, and no volume for backend config. | `backend/Dockerfile` |
| D7 | Repo hygiene: no root `.gitignore`, `__pycache__` and `.pytest_cache` present, a stale `project.zip`, and the npm package is named `frontent`. | repo root |

### 6.7 Tests

- The 5 collected tests need a running PostgreSQL that is already seeded with `admin@company.az`; there is no isolated test database. The order test changes real inventory; the model test writes to the live database.
- `backend/tests/test_excel_importer` has **no `.py` extension**, so pytest does not collect it (the cache in `.pytest_cache` lists only the other 5 tests).
- No tests exist for: courier permissions, delivery, cancel, insufficient stock, double-dispatch, or role denial on any route other than an anonymous `GET /locations`.
- The cached last run (`lastfailed` is `{}`) suggests the 5 tests passed on the author's machine. I did not run them: no database is reachable from this session.

### 6.8 Excel importer

- `generate_sku` uses Python's built-in `hash()` of the product name. That value changes between Python processes (hash randomization), so the SKU is **not** deterministic as its docstring claims. Re-importing the same workbook creates duplicate products instead of updating prices.
- `commit_import` attaches opening stock to `Location.first()` with no ordering, i.e. an arbitrary warehouse.

## 7. What is sound

- Price is snapshotted onto `order_items.unit_price` at draft time.
- Confirm / dispatch are transactional and lock rows; stock cannot be over-reserved by concurrent requests on one database.
- Roles are read from the database on each request, so changing or deactivating a user takes effect immediately.
- Database check constraints (when migrated) back up the application stock checks.
- Pydantic v2 schemas validate order item quantity (`> 0`) and duplicate products per order.
