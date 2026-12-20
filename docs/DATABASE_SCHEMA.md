# Database Schema

Source of truth for this document: `backend/app/models/models.py` and the Alembic migrations (`4020e4b8748f`, `b87a3fb3a072`, `c3a9e1f4d2b7`). Database: PostgreSQL. Every primary key is a UUID generated in Python (`uuid.uuid4`). All timestamps are `timestamptz`, defaulted in Python to UTC now (no server-side defaults).

Status marks: ✅ implemented, ⚠️ partial / defective, ❌ not implemented.

---

## 1. Entity overview

```
users ─┬─< orders >── customers
       │      │
       │      ├─< order_items >── products
       │      │
       │      └─< deliveries >── users (courier, nullable, never populated)
       │
       └─< stock_movements >── locations, products

locations ─< inventory >─ products      (unique per location + product)
orders ──── locations (source_location_id)
```

Eight tables. There is **no** table for assignments, companies, couriers (couriers are `users` with role `courier`), payments, invoices, GPS positions, or audit logs.

## 2. Tables

### `users`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| full_name | varchar(150) | no | |
| email | varchar(255) | no | unique index `ix_users_email` |
| password_hash | varchar(255) | no | bcrypt; seed script writes unsalted SHA-256 |
| role | varchar(20) | no | `admin` / `employee` / `courier` (enum is Python-only; **no DB constraint**) |
| is_active | boolean | no | |
| created_at | timestamptz | no | |

### `customers`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| name | varchar(150) | no | |
| phone | varchar(50) | no | no uniqueness, no format check |
| address | text | no | |
| latitude, longitude | double | yes | no range check |
| courier_id | UUID | yes | FK `users.id`, indexed. The courier who owns the customer. Required by the API for new customers; null only for legacy rows. (Step 3) |
| created_at | timestamptz | no | |

**Missing:** created-by, active flag, updated-at.

### `locations`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| name | varchar(100) | no | |
| region | varchar(100) | no | |
| address | text | no | |
| latitude, longitude | double | yes | |
| is_active | boolean | no | |
| created_at | timestamptz | no | |

### `products`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| sku | varchar(50) | no | unique index `ix_products_sku` |
| name | varchar(255) | no | |
| brand | varchar(100) | no | |
| category | varchar(100) | no | free text (e.g. Azerbaijani category names) |
| viscosity_grade | varchar(50) | yes | |
| package_type | varchar(50) | yes | |
| unit_capacity | numeric(10,2) | no | |
| unit_of_measure | varchar(10) | no | default `"L"` (Python), values seen `L`, `KG` |
| base_price | numeric(10,2) | no | no check for non-negative |
| is_active | boolean | no | |
| created_at | timestamptz | no | |

### `inventory`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| location_id | UUID | no | FK `locations.id` |
| product_id | UUID | no | FK `products.id` |
| physical_quantity | int | no | |
| reserved_quantity | int | no | |

Constraints:
- `uq_location_product`: unique `(location_id, product_id)`. ✅
- `chk_physical_qty_positive`: `physical_quantity >= 0`. ⚠️ Alembic only
- `chk_reserved_qty_positive`: `reserved_quantity >= 0`. ⚠️ Alembic only
- `chk_reserved_less_than_physical`: `reserved_quantity <= physical_quantity`. ⚠️ Alembic only

"Alembic only" means these exist only in migration `b87a3fb3a072`, **not** in `models.py`. A database built with `Base.metadata.create_all()` (as `scripts/setup_docker_db.py` does) will not have them. `available_quantity` is a Python property (`physical - reserved`), not a column.

### `orders`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| order_number | varchar(50) | no | unique index; format `ORD-<epoch>-<4 hex>` |
| customer_id | UUID | no | FK `customers.id` |
| source_location_id | UUID | no | FK `locations.id` |
| created_by_id | UUID | no | FK `users.id` |
| courier_id | UUID | yes | FK `users.id`, indexed. Copied from the customer at creation; changes only through an accepted handover or an admin override. (Step 3) |
| status | varchar(30) | no | `draft` / `confirmed` / `allocated` / `dispatched` / `delivered` / `cancelled` (no DB constraint) |
| created_at, updated_at | timestamptz | no | `updated_at` has an ORM `onupdate` |

Who did each step and when is recorded in `order_events`.

### `order_items`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| order_id | UUID | no | FK `orders.id`; ORM cascade `all, delete-orphan` |
| product_id | UUID | no | FK `products.id` |
| quantity | int | no | validated `> 0` only in the Pydantic schema, not in the DB |
| unit_price | numeric(10,2) | no | snapshot of `products.base_price` at draft time |

No unique `(order_id, product_id)`; duplicate prevention is application-level only.

### `deliveries`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| order_id | UUID | no | FK `orders.id`; **not unique**, so multiple deliveries per order are possible |
| courier_id | UUID | yes | FK `users.id`; **never written by any code** |
| status | varchar(30) | no | values in code: `pending`, `in_transit`, `delivered`, `cancelled`; enum also defines `assigned`, `picked_up`, `failed`, `returned_pending_inspection` (unused) |
| assigned_at, dispatched_at, delivered_at | timestamptz | yes | **never written** |
| created_at | timestamptz | no | |

### `stock_movements`
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| location_id | UUID | no | FK `locations.id` |
| product_id | UUID | no | FK `products.id` |
| quantity_delta | int | no | signed |
| reason | varchar(50) | no | `dispatch`, `opening_stock`, `opening_stock_excel_import`, or `manual_adjustment: <text>` |
| reference_id | varchar(100) | yes | order id as text, or `EXCEL-<sku>`; not a foreign key |
| created_by_id | UUID | yes | FK `users.id`; null for Excel-import movements |
| created_at | timestamptz | no | |

Described as "immutable" in a route docstring, but nothing in the database prevents update or delete.

### `customer_courier_history` (Step 3)
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| customer_id | UUID | no | FK `customers.id`, indexed |
| courier_id | UUID | no | FK `users.id` |
| assigned_by_id | UUID | yes | FK `users.id`; null = set by the migration |
| note | varchar(255) | yes | |
| assigned_at | timestamptz | no | |
| ended_at | timestamptz | yes | null = current assignment. Partial unique index `uq_customer_open_assignment`: one open row per customer |

Rows are never deleted. Reassignment closes the open row and inserts a new one.

### `order_handovers` (Step 3)
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| order_id | UUID | no | FK `orders.id`, indexed. Partial unique index `uq_order_pending_handover`: one `pending` handover per order |
| from_courier_id | UUID | no | FK `users.id` |
| to_courier_id | UUID | yes | FK `users.id`; null = open to any courier (set to the acceptor on accept) |
| status | varchar(20) | no | `pending` / `accepted` / `declined` / `cancelled` |
| note | varchar(255) | yes | |
| created_at, resolved_at | timestamptz | no / yes | |
| resolved_by_id | UUID | yes | FK `users.id` |

### `order_events` (Step 3)
| Column | Type | Null | Notes |
|--------|------|:----:|-------|
| id | UUID | no | PK |
| order_id | UUID | no | FK `orders.id`, indexed |
| actor_id | UUID | yes | FK `users.id`; null = migration |
| action | varchar(30) | no | `created`, `confirmed`, `dispatched`, `load_checked`, `delivered`, `cancelled`, `courier_assigned`, `courier_changed`, `handover_offered`, `handover_accepted`, `handover_declined`, `handover_withdrawn` |
| from_status, to_status | varchar(30) | yes | order status before / after |
| note | varchar(255) | yes | |
| created_at | timestamptz | no | |

## 3. Migrations

| Revision | Date | Content |
|----------|------|---------|
| `4020e4b8748f` | 2026-10-20 | Creates all 8 tables and the unique indexes |
| `b87a3fb3a072` | 2026-10-22 | Adds the 3 inventory check constraints |
| `c3a9e1f4d2b7` | 2026-12-20 | Step 3: `customers.courier_id`, `orders.courier_id`, tables `customer_courier_history`, `order_handovers`, `order_events`. Backfill: if exactly one active courier exists, unassigned customers, orders and deliveries get that courier (with history and event rows). Downgrade drops the new columns and tables. |

`alembic/env.py` takes the database URL from `Settings.SQLALCHEMY_DATABASE_URI` and overrides the placeholder in `alembic.ini`. The backend container runs `alembic upgrade head` on start.

## 4. Seed data (`scripts/seed_synthetic_data.py`)

2 locations (Baku Central Warehouse, Ganja Depot), 10 products (E-TEC and MASTER lines), 1 admin, 1 courier, 1 customer, and 50 units of every product in the Baku warehouse with matching opening-stock movements. No employee user is seeded. Passwords are bcrypt-hashed (Step 2b). The customer belongs to the courier, with one history row (Step 3).

## 5. Schema gaps against the business rules

| Rule (`docs/AGENTS.md`) | Schema support | Status |
|-------------------------|----------------|:------:|
| 1. Every customer belongs to the company | No company table or column; single-tenant by convention | ⚠️ |
| 2. Every customer has a primary assigned courier | `customers.courier_id` (nullable for legacy rows; the API requires it) | ✅ |
| 3. Orders inherit the customer's courier | `orders.courier_id` set from the customer; `deliveries.courier_id` kept in step | ✅ |
| 4. Only admins reassign customers | `customer_courier_history`; route is admin-only | ✅ |
| 5. Couriers cannot take unauthorized orders | `orders.courier_id` + `order_handovers` (explicit accept) | ✅ |
| 6. Assignment history preserved | `customer_courier_history`, `order_events` | ✅ |
| 7. Admins access all records | No row-level restrictions exist | ✅ |
| 8. Inventory changes recorded | `stock_movements` covers physical changes only | ⚠️ |

Other schema observations:
- Status and role columns are plain strings with no check constraint; a bad value can be written by any code path.
- No indexes beyond the primary keys, the three unique indexes, and the FK columns PostgreSQL does not index automatically. `orders.customer_id`, `orders.status`, `deliveries.order_id`, `deliveries.courier_id` and `stock_movements.(product_id, location_id, created_at)` are unindexed.
- Cascade behaviour: only `orders → order_items` cascades in the ORM. All other foreign keys have no `ON DELETE` rule, and there are no delete endpoints.
- Money columns are `numeric(10,2)`; currency (AZN) is implied, not stored.
