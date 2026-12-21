# Changelog

## 2026-12-21 - Request log

- `backend/app/core/request_log.py`: one log line per API call (method, path, status, time, user id from a valid token, IP). Query string, bodies and tokens are never logged; `/health` is skipped. See it with `docker compose logs backend`. No schema change.

## 2026-12-21 - Azerbaijani presentation for one machine

- `docs/teqdimat-az.pptx`: 17-slide deck in Azerbaijani (adds Frontend, Backend, PostgreSQL, Docker, Dockerfile, order flow and logs slides) for a single Ubuntu machine, with long speaker notes written to be said aloud.
- `docs/teqdimat-izah.md`: speaker guide (who says what, plain-language glossary, 16 likely questions with answers, honest notes, day-of checklist).
- `docs/architecture-one-vm-az.svg` / `.png`: Azerbaijani diagram of the one-machine setup (user, Cloudflare tunnel, containers and ports, Telegram, GitHub).

## 2026-12-21 - No fixed demo passwords, deactivate accounts, login rejects inactive users

### Why
The seed script, the test setup and the database setup script contained fixed passwords (`admin123`, `courier123`) for well-known
e-mails. On a public site that is an open door.

### Changed (no schema change)
- `seed_synthetic_data.py`: passwords come from `SEED_ADMIN_PASSWORD` / `SEED_COURIER_PASSWORD`, otherwise random and printed once.
  Tests still expect `admin123`, so seed the TEST database with those variables (recipe in CLAUDE.md).
- `setup_docker_db.py`: admin e-mail and password from `ADMIN_EMAIL` / `ADMIN_PASSWORD`; no password in the code.
- `scripts/deactivate_users.py` (new, `--dry-run`): switch accounts off; the demo accounts by default; refuses to remove the last active admin.
- `POST /auth/login` now answers 401 for a deactivated account too (before, it still handed out a token that every other call refused).
- `docs/DEPLOYMENT.md`: "Before the site goes public" checklist.
- Tests: `tests/test_deactivate_users.py` (4); 80 backend tests in total.
- `docs/presentation.pptx`: 11 slides for the presentation (problem, what we built, architecture, containers, Cloudflare and DNS, security, Git to production, live demo, problems solved), with speaker notes.
- `docs/architecture.svg` / `.png`: one diagram of the whole system (user, DNS, Cloudflare tunnel, VM1 containers and ports, Tailscale, VM2, Telegram, GitHub).

## 2026-12-21 - Telegram bot added to the VM1 compose file

### Why
`deploy/vm1/docker-compose.yml` ran only the site and the tunnel, so after a VM1 reboot the bot (course variant 2) would not come back.

### Changed (deploy files and docs only)
- `deploy/vm1/docker-compose.yml`: new `telegram_bot` service (built from `automation/`, `restart: always`, state volume, starts after the
  backend is healthy). It reads stock from the VM2 database and changes orders only through the backend API.
- `deploy/vm1/.env.example`: bot token, allowed chat ids, bot service account, report settings. A missing token or chat-id list stops
  `docker compose up` with a clear message instead of starting a bot that answers nobody or crashes.
- `docs/DEPLOYMENT.md` and `README.md`: bot in the diagram text, setup step (bot account via `create_admin.py --role employee`), reboot test, troubleshooting.

## 2026-12-21 - Database VM reachable over Tailscale, protected by pg_hba.conf

### Why
The two VMs are our own laptops on different networks, so a shared LAN address cannot work. The old docs also relied on a `ufw` rule
to restrict port 5432, but ports published by Docker bypass `ufw`, so that wall did not exist.

### Changed (deploy files and docs only; no code or schema change)
- `deploy/vm2/pg_hba.conf` (new): PostgreSQL accepts only VM1's Tailscale IP, with a password; everyone else is refused.
- `deploy/vm2/docker-compose.yml`: mounts `pg_hba.conf`; the port is published on VM2's Tailscale IP only.
- `deploy/vm1/.env.example`, `deploy/vm2/.env.example`: the database host and bind address are Tailscale IPs.
- `docs/DEPLOYMENT.md`: Tailscale setup, corrected protection explanation, optional `DOCKER-USER` iptables rule, reboot and troubleshooting notes.
- Checked with a throwaway Postgres: the allowed address connects, a wrong password fails, any other address gets `no pg_hba.conf entry`.

## 2026-12-21 - Order details everywhere

### Added
- Order details dialog (web): customer with phone and address, courier, every product with SKU, size, quantity, unit price, line total, and the order total. Open it from the order number or the Details button on the Orders page, or by tapping the items in the courier app.
- Orders table shows the items and the total; phone cards show the items summary and total.
- Bot: order messages now show unit price and line total per product.
- No API or schema change (the order response already carried these fields).

## 2026-12-21 - Telegram bot: interactive orders

### Added
- New order wizard in the bot: customer, warehouse, product, quantity (quick buttons or a typed number), review, create. Open-orders list with Confirm, Dispatch (asks first), Load checked, Cancel (asks first) and History.
- `automation/bot/api.py`: the bot talks to the backend API with its own service account (role `employee`, `BOT_API_EMAIL` / `BOT_API_PASSWORD`), so stock rules and the audit log apply. The bot cannot mark deliveries (courier or admin only). Orders are cancelled, not deleted.
- `backend/scripts/create_admin.py --role employee` creates the bot account.
- 17 new bot tests (24 in total) and a manual end-to-end check `automation/tests/live_flow_check.py`.

### Notes
- "Load checked" is only offered after dispatch, as the backend requires.
- Without `BOT_API_EMAIL` / `BOT_API_PASSWORD` the bot stays read-only and the order buttons are hidden.

## 2026-12-21 - Frontend redesign (design only, no API, route, auth or schema changes)

### Added
- Shared UI kit in `frontend/src/components/`: `Button`, `Input` (Input / Select / Textarea / FilterSelect with linked labels), `Card`, `Badge`, `Table`, `Modal` (Esc, focus trap, bottom sheet on phones), `States` (page header, loading, empty, error), `Feedback` (toasts and a confirm dialog), plus `hooks/useAsync.ts`.
- Order status badges with a distinct colour and icon each: draft, confirmed, dispatched, delivered, cancelled.
- Responsive sidebar with a mobile drawer and a skip link; new login page (show/hide password); dashboard stat cards (stock lines, low stock, open orders, out for delivery) and a low-stock list.
- Search on customers and inventory, location filter on inventory, courier-app bottom tab bar with large touch targets.
- "Adjust Stock" now opens a form and calls the existing `/inventory/adjust` endpoint (the button used to do nothing).

### Changed
- Every page shows loading, empty and error states; `window.confirm`, `alert` and `prompt` are replaced by dialogs and toasts.
- Tables become card lists on phones.

### Not done
- The brief mentions a Products page (add / edit / remove). The backend has no product edit or delete endpoint, so it needs an API change first.

## 2026-12-21 - Course requirements: CRUD, bot access control, two-VM deployment

### Added
- `PUT /customers/{id}` (partial edit) and `DELETE /customers/{id}` (admin or owning courier; refused with 409 when the customer has orders). Edit and Delete buttons on the Customers page. 76 backend tests.
- Step 3b frontend: courier app tabs (route, orders, handovers, new order), admin order screen with history, load check, change courier, cancel; customers show their courier.
- `deploy/vm1` (frontend + backend + Cloudflare tunnel), `deploy/vm2` (PostgreSQL only, private IP, firewall) and `deploy/vm2/backup.sh` (daily dump). `docs/DEPLOYMENT.md`, `docs/architecture-web.svg/png`, root `README.md`.
- `frontend/nginx.conf` proxies `/api/` to the backend, so the whole site can use one address.

### Changed
- Telegram bot: an empty `TELEGRAM_CHAT_IDS` now means nobody is allowed (it used to mean everybody). Strangers get no reply; their chat id is only written to the log. A global error handler and try/except in the scheduled jobs keep the bot alive.
- CI: removed the SSH deploy job, upgraded actions to Node 24 versions, added `automation/pytest.ini`.
- No database schema change.

## 2026-12-20 - Step 3: courier ownership, order handovers, order audit log (schema change, approved)

### Why
The business works like this: customers phone their own courier, who notes the order on paper, confirms it and loads the
goods at the warehouse; a warehouse worker notes loads on a clipboard. The admin wants to see and control all of it.
Decisions are recorded in `docs/BUSINESS_RULES.md` section C.

### Schema (migration `c3a9e1f4d2b7`, additions only)
- `customers.courier_id`, `orders.courier_id` (nullable, indexed).
- New tables `customer_courier_history`, `order_handovers`, `order_events` (see `docs/DATABASE_SCHEMA.md`).
- Backfill: with exactly one active courier, existing customers, orders and deliveries were assigned to that courier
  (on the real database: Samir, 1 customer, 13 orders), with history and event rows.

### Changed API behaviour
- Couriers see only their own customers (`GET /customers`) and orders (`GET /orders`); another courier's order answers `404`.
- Couriers may now create customers (assigned to themselves; this relaxes Step 2d) and orders for their own customers,
  and confirm, dispatch (load), cancel and deliver their own orders. Admin/employee must name a courier for new customers.
- `deliver` is limited to the order's courier or an admin (any courier could deliver any order before).
- `CustomerResponse` and `OrderResponse` gained `courier_id`; `OrderCreate` gained optional `courier_id` (admin only).
- Deliveries now record `courier_id`, `assigned_at`, `dispatched_at`, `delivered_at`.
- `dispatch` returns `409` (was 500) when the inventory row is missing or inconsistent.

### Added
- `PUT /customers/{id}/courier` (admin), `GET /customers/{id}/history` (admin, employee).
- `PUT /orders/{id}/courier` (admin), `POST /orders/{id}/check-load` (admin, employee), `GET /orders/{id}/events`.
- Handovers: `POST /orders/{id}/handover`, `GET /orders/handovers`, `POST /orders/handovers/{id}/accept|decline|withdraw`.
- `GET /users/couriers`.
- Seed: the demo customer belongs to the demo courier.
- `tests/test_courier_flow.py` (13 tests); updated customer and cancel tests for the new rules.

### Verified
- All 70 backend tests pass against `oil_logistics_test`. The migration was tested up, down and up again; `alembic check` shows no drift.
- Real database backed up to `~/oil-backups/before_step3_migration.sql`, then migrated by the backend on start.
  The courier logs in and sees his 13 orders and 1 customer; no 500 errors in the log.

### Known gaps
- No frontend screens yet for creating orders as a courier, handovers, check-load or the history views (API only).
  The existing courier screen keeps working (it now receives only the courier's own orders).

## 2026-12-20 - Step 2f: safe manual stock adjustment

### Changed API behaviour (no schema changes)
- `POST /inventory/adjust` now goes through `InventoryService.adjust_stock`: row lock, `quantity_delta = 0` returns `400`,
  stock below the reserved amount returns `400` (was a 500 from the CHECK constraint), and deducting from a missing
  inventory row returns `400`. Unknown location or product returns `404` (was 500).
- `reason` must be 1-30 characters after trimming (`422` otherwise). It is stored as `manual_adjustment: <reason>` in a
  50-character column, so longer reasons used to fail with a 500. The response body is unchanged.

### Added
- `tests/test_inventory_adjust.py` (10 tests). The `auth_headers` test fixture deactivates temporary users it cannot
  delete because other rows reference them.

### Verified
- All 55 backend tests pass against `oil_logistics_test`.

## 2026-12-20 - Step 2e: order validation and cancel endpoint

### Changed API behaviour (no schema changes)
- `POST /orders` validates the customer, source location and every product **before** creating the order: unknown ids
  return `404` (unknown customer/location used to be a 500), and a failed request no longer leaves a half-written order.
  An empty `items` list returns `422` (was accepted).

### Added
- `POST /orders/{id}/cancel` (`admin`, `employee`) using the existing `OrderService.cancel_order`. Cancelling twice returns
  `400` (was a silent no-op). If the reservation cannot be released (inventory row missing or too small) it returns `409`
  and changes nothing; it used to crash on the missing row.
- `tests/test_order_validation.py` (12 tests).

### Verified
- All 45 backend tests pass against `oil_logistics_test`.

## 2026-12-20 - Step 2d: permissions on products and customers

### Changed API behaviour (no schema changes)
- `GET /products` requires login (was public; `401` without a token). No frontend page or the Telegram bot used it anonymously.
- `POST /customers` is limited to `admin` and `employee`; couriers get `403`. `GET /customers` stays open to all logged-in roles
  because the map and order pages read it.

### Added
- `tests/conftest.py` fixture `auth_headers(role)` (temporary user per role, deleted after the test); `tests/test_permissions.py` (8 tests).
- `docs/API_DOCUMENTATION.md` updated for Steps 2b-2d (401 table, bcrypt-only login, products, customers).

### Verified
- All 33 backend tests pass against `oil_logistics_test`.

## 2026-12-20 - Step 2c: strong SECRET_KEY, 401 for every token failure

### Security (no schema changes)
- The backend refuses to start when `SECRET_KEY` is a publicly known value (the code default or the `.env.example`
  placeholder) or shorter than 32 characters. `ALLOW_INSECURE_DEV_SECRET=true` overrides this for local development only.
  `docker-compose.yml` no longer supplies a default key.
- Changing `SECRET_KEY` logs out everyone who is logged in: tokens signed with the old key stop working.

### Changed API behaviour
- Invalid, expired or forged tokens now return **401** with `WWW-Authenticate: Bearer` (was 403). A token whose user
  was deleted or deactivated also returns 401 (was 404 / 400). A token with a missing or malformed subject returns 401
  (could previously crash with a 500). The frontend already logs out on 401, so expired sessions now end cleanly.

### Added
- `backend/tests/conftest.py` (random strong test key), `backend/tests/test_token_security.py` (14 tests).

### Verified
- All 25 backend tests pass against `oil_logistics_test`.

## 2026-12-20 - Step 2a/2b: remove hard-coded credentials, bcrypt-only login

### Security (no schema or API-contract changes)
- Deleted `backend/scripts/update_admin.py`: it contained a hard-coded e-mail and password and was pushed to GitHub,
  so that password stays visible in git history and must be treated as exposed. Use `scripts/create_admin.py` instead.
- Login accepts only bcrypt hashes. The SHA-256 fallback in `api/v1/auth.py` is removed. `security.verify_password`
  returns `False` (login answers 401) for a missing or unrecognized hash, where it used to raise an error.
- `scripts/seed_synthetic_data.py` now hashes seed users with bcrypt (`get_password_hash`).

### Added
- `backend/scripts/rehash_seed_users.py` (data only, supports `--dry-run`): converts SHA-256 hashes of the known seed
  users to bcrypt and lists any account it cannot convert, which then needs a password reset.
- `backend/tests/test_password_hashing.py` (6 tests).

### Data
- The pre-Docker data lived in a local PostgreSQL 18 (`localhost:5432/oil_logistics`), not in the Docker volume. It was copied
  into the Docker database with `pg_dump --data-only` (same migration `b87a3fb3a072`); backups are in `~/oil-backups/`, outside the repo.
- Ran `rehash_seed_users.py` on the Docker database: 1 courier converted to bcrypt.

### Verified
- All 11 backend tests pass against a freshly migrated and seeded `oil_logistics_test` database.
- Backend rebuilt; `/health` OK; courier login returns 200 after the rehash.

## 2026-12-20 - Step 1: make the stack runnable with one command

### Fixed (no schema or API-contract changes)
- Backend ignored `DATABASE_URL` set by docker-compose and used a different default (`oil_admin@localhost`, `psycopg` v3 driver that is not installed). `config.py` now reads `DATABASE_URL`; `SQLALCHEMY_DATABASE_URI` is kept as a computed property so `session.py` and `alembic/env.py` are unchanged.
- `requirements.txt` was missing `pandas` (Excel importer) and `email-validator` (`EmailStr` in schemas): the backend container would crash on import.
- Backend image now runs `alembic upgrade head` before starting.

### Added
- `GET /health`, compose healthchecks, `CORS_ORIGINS` and `SECRET_KEY` from environment.
- `VITE_API_URL` build argument: frontend and backend can run on different machines.
- `backend/scripts/create_admin.py` (credentials from arguments/env, min. 8 characters).
- Root `.gitignore`, `.env.example`; Postgres port bound to 127.0.0.1; Telegram bot behind compose profile `bot`.

### Verified
- Alembic migrations, seed script, new admin login, `/health` and all 5 existing tests pass against PostgreSQL 16.
- Docker images were not built in this environment.

### Known issues (planned for Step 2)
- `scripts/update_admin.py` contains a hard-coded e-mail and password: treat that password as exposed and change it.
- Seed users use SHA-256 hashes; login still has a SHA-256 fallback.

## 2026-11-18

### Documentation only (no code, schema, or API changes)
- Populated `PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `BUSINESS_RULES.md`, `API_DOCUMENTATION.md` and `DEVELOPMENT_ROADMAP.md` from a read-only inspection of the existing implementation.
- Recorded architectural problems in customer ownership, courier assignment and order permissions (see `ARCHITECTURE.md` §6).
- Roadmap entries are proposals only and are not approved.
- Tests were not run (no database available during the inspection).
