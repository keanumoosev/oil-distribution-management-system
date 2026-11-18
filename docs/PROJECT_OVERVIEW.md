# Project Overview

**Project:** Engine Oil Warehouse and Distribution Management System
**Documented:** 2026-11-18, from a read-only inspection of the code in this repository.
**Scope of this document:** what exists today. Nothing here describes planned work unless it is explicitly labelled **Not implemented**.

Status legend used across all docs:

| Mark | Meaning |
|------|---------|
| ✅ | Implemented and wired up in the code |
| ⚠️ | Partially implemented, or implemented but with a defect |
| ❌ | Not implemented (planned in `AGENTS.md` / `project_status.md`, or implied by a business rule) |

---

## 1. What the system is

A single-company system for an engine-oil distributor in Azerbaijan (prices in AZN, Azerbaijani category names, warehouses in Baku and Ganja in the seed data). It tracks a product catalogue, stock per warehouse, customers, and orders that move from draft to delivered. Office staff use a web dashboard; couriers use a mobile-style page.

## 2. Technology stack (verified from code)

| Layer | Technology | Evidence |
|-------|-----------|----------|
| Backend API | Python, FastAPI, SQLAlchemy 2.0 (`Mapped[]` style), Pydantic v2 | `backend/app/` |
| Database | PostgreSQL 15 (Docker image), UUID primary keys | `docker-compose.yml`, `models.py` |
| Migrations | Alembic, 2 revisions | `backend/alembic/versions/` |
| Auth | OAuth2 password flow, JWT (HS256, python-jose), bcrypt via passlib | `core/security.py`, `api/deps.py` |
| Frontend | React 19, TypeScript, Vite, Tailwind v4, Axios, react-router v7, react-leaflet | `frontend/package.json` |
| Maps | OpenStreetMap tiles via Leaflet (display only) | `frontend/src/pages/Map.tsx` |
| Data import | pandas + openpyxl Excel price-list parser | `services/excel_importer.py` |
| Packaging | Dockerfiles for backend and frontend (nginx), `docker-compose.yml` | repo root |
| Tests | pytest (5 collected tests, 1 uncollected file) | `backend/tests/` |

## 3. Feature status

### Implemented

| Area | Feature | Status |
|------|---------|--------|
| Auth | Login with email and password, JWT, `/auth/me` profile | ✅ |
| Auth | Three roles: `admin`, `employee`, `courier`; role check dependency on routes | ✅ |
| Catalogue | List products (search, brand, category, pagination), create product | ✅ |
| Locations | List active locations, create location (admin only) | ✅ |
| Inventory | List stock per location with physical / reserved / available quantities | ✅ |
| Inventory | Manual stock adjustment with a `stock_movements` record | ⚠️ (see ARCHITECTURE.md §6) |
| Inventory | DB check constraints: no negative stock, reserved never exceeds physical | ✅ (only if created through Alembic, see §6) |
| Customers | List customers, create customer (name, phone, address, optional lat/long) | ⚠️ (no ownership or courier link) |
| Orders | Create draft order with price snapshot per item | ✅ |
| Orders | Confirm order: reserves stock, creates a `deliveries` row | ✅ |
| Orders | Dispatch order: deducts physical and reserved stock, writes stock movements | ✅ |
| Orders | Mark dispatched order as delivered | ⚠️ (no courier ownership check) |
| Concurrency | Row locks (`SELECT ... FOR UPDATE`) on order and inventory rows during confirm / dispatch / deliver | ✅ |
| Import | Excel price-list parser with dry-run, CLI script, optional opening stock | ⚠️ (SKU not stable across runs) |
| Frontend | Login, role-based route guard, dashboard (low stock), inventory table, orders table, customers table, map | ✅ |
| Frontend | Courier page `/courier`: lists dispatched orders, "Mark as Delivered" | ⚠️ (shows all orders, see ARCHITECTURE.md) |

### Not implemented

| Area | Missing feature | Where it is expected |
|------|-----------------|---------------------|
| Customers | Primary assigned courier per customer | `docs/AGENTS.md` rule 2 |
| Customers | Orders inheriting the customer's courier | rule 3 |
| Customers | Admin-only reassignment of customers | rule 4 |
| Customers | Assignment history | rule 6 |
| Orders | Courier assignment on orders or deliveries (`deliveries.courier_id` exists but is never written) | rule 5 |
| Orders | Cancel endpoint (service method exists, no route) | n/a |
| Orders | Order create form in UI (only a hard-coded "Create Sample Order" button) | n/a |
| Delivery | Delivery statuses beyond pending / in_transit / delivered / cancelled (picked up, failed, returned) | enum values defined, never used |
| GPS | Live courier GPS tracking (see §4) | `docs/AGENTS.md` "GPS: inspect" |
| Users | User management API (create / deactivate users, change password) | `UserCreate` schema exists, unused |
| Inventory | UI for stock adjustment (the "Adjust Stock" button has no handler) | n/a |
| Customers | Customer create / edit form in UI (API create exists) | n/a |
| Ops | Reports, invoices, payments, returns handling | not referenced anywhere in code |

## 4. GPS: what actually exists

`docs/AGENTS.md` asks to inspect the GPS implementation. Finding: **there is no GPS tracking.** The only geographic data is:

- static `latitude` / `longitude` columns on `locations` and `customers`, entered manually;
- a Leaflet map page that plots warehouses and customers from those stored coordinates.

There is no courier position field, no endpoint that receives positions, no browser geolocation call, no websocket, and no geocoding. The `project_status.md` phrase "interactive OpenStreetMap logistics tracker" refers only to this static map.

## 5. Repository layout

```
backend/
  app/
    main.py            FastAPI app, CORS, router registration
    api/deps.py        DB session, current user, role checker
    api/v1/            auth, products, locations, inventory, customers, orders
    core/              settings, JWT and password hashing
    db/                engine / session, declarative base
    models/models.py   all ORM models and enums
    schemas/schemas.py Pydantic request / response models
    services/          order_service (used), excel_importer (used by CLI), inventory_service (unused)
  alembic/             2 migrations
  scripts/             seed data, Excel import CLI, admin / docker setup helpers
  tests/               3 collected test files + 1 uncollected
frontend/src/          pages, layouts, AuthContext, Axios client
docs/                  these documents + AGENTS.md
project_status.md      running milestone log (phases 1 to 9 complete)
project.zip            stale nested snapshot dated 2026-10-22 (not used by the app)
```

Note: the root `AGENTS.md` is an empty file. The working instructions are in `docs/AGENTS.md`.

## 6. Project history (from `project_status.md`)

Phases 1 to 9 are recorded as complete: schema and migrations, Excel import, JWT and RBAC, order lifecycle with row locks, React dashboard. The log lists Phase 10 (courier mobile view) as next. In the code, the courier page exists in a minimal form (list dispatched orders, mark delivered); the planned delivery status flow (picked up, in transit, delivered / failed) is not built. The Phase 7 entry mentions "Courier Assignment"; that is not present in the code.

## 7. Where to read next

- `ARCHITECTURE.md`: structure, data flow, and the architectural problems.
- `DATABASE_SCHEMA.md`: tables, constraints, and schema gaps.
- `BUSINESS_RULES.md`: the eight rules in `docs/AGENTS.md` checked against the code.
- `API_DOCUMENTATION.md`: every route with its real permissions.
- `DEVELOPMENT_ROADMAP.md`: proposed next steps. Nothing there is approved.
