# Engine Oil Logistics: handoff for Claude Code

Read this file first, then `docs/AGENTS.md` (project rules), `docs/ARCHITECTURE.md`,
`docs/BUSINESS_RULES.md` and `docs/DEVELOPMENT_ROADMAP.md`.

## How to work with this user
- Reply in **English**. The user is learning Docker/Linux: give small steps and copy-paste commands.
- Work **step by step**. Show a short plan and wait for approval before editing files.
- **Never change the database schema without explicit approval** (docs/AGENTS.md). Keep API compatibility,
  validate inputs, enforce permissions on the backend, test critical paths, update `docs/CHANGELOG.md`.
- Never write real passwords or tokens into files, commits or chat. Do not commit `.env`.

## What the project is
Warehouse and distribution system for engine oil. FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL (backend/),
React + Vite + TypeScript + Tailwind v4 (frontend/), Telegram stock bot (automation/).
Roles: admin, employee, courier. Order flow: draft -> confirmed -> dispatched -> delivered (cancel allowed before dispatch).

## How to run (Docker is the intended way; do not start uvicorn or npm by hand)
```bash
cd ~/engine-oil-logistics
docker compose up -d --build        # db + backend + frontend
docker compose ps
curl http://localhost:8000/health   # {"status":"ok"}
```
App: http://localhost:5173 . API docs: http://localhost:8000/docs . Telegram bot: `docker compose --profile bot up -d`.
Create or reset an admin: `docker compose exec backend python scripts/create_admin.py --email ... --password ...`.
Backend tests (need seeded data): `cd backend && python -m pytest -q -c ../pytest.ini --rootdir=.` with `DATABASE_URL` set.
The tests log in as the seeded `admin@company.az` / `admin123`. The seed script no longer has fixed passwords, so seed the TEST database with
`SEED_ADMIN_PASSWORD=admin123 SEED_COURIER_PASSWORD=courier123 python scripts/seed_synthetic_data.py` (never on a real or public database).

## Local database facts
The Docker volume was created with user `oil_admin`, database `oil_logistics` (not `admin` / `engine_oil_logistics`).
These values are in the user's root `.env` (POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB). Compose builds DATABASE_URL from them.
The real data was originally in a local (non-Docker) PostgreSQL 18 on port 5432, now stopped. On 2026-12-20 it was copied
into the Docker DB; backups are in `~/oil-backups/`. Run tests against the `oil_logistics_test` database in the Docker
Postgres (migrated and seeded), never against `oil_logistics`: source `.env`, then set
`DATABASE_URL=postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@localhost:5432/oil_logistics_test` and run pytest from `backend/` with `../venv/bin/python`.

## Pitfalls already hit (do not repeat)
1. **Shell variables beat `.env` in Compose.** VS Code had `python.terminal.useEnvFile: true`, which exported old
   POSTGRES_* values into terminals, so the backend kept using the wrong user. It is now set to false. If the database
   login fails, run `env | grep -E "POSTGRES|DATABASE"` and `docker compose config | grep DATABASE_URL`.
2. **SQLAlchemy 2.1** treats plain `postgresql://` as psycopg v3. The project uses psycopg2, so
   `Settings.SQLALCHEMY_DATABASE_URI` rewrites the URL to `postgresql+psycopg2://`. Keep that.
3. `docker compose up -d` does not rebuild images. Use `--build` or `--force-recreate` after code or env changes.
4. Heredoc commands (`cat > file <<'EOF'`) are for the terminal only. One was once pasted into `config.py` by mistake,
   which crash-looped the backend with `NameError: name 'cat' is not defined`.
5. Ports 5432 and 8000 may be taken by a local Postgres or a stray uvicorn. Check with `sudo ss -ltnp | grep -E ':8000|:5432'`.
6. Unpinned requirements break builds. Pinning versions is planned for Step 5.

## Done so far
- **Step 1 (runnable stack), done and verified:** config reads DATABASE_URL, SECRET_KEY, CORS_ORIGINS from the environment;
  `alembic upgrade head` runs on backend start; `/health`; healthchecks; `VITE_API_URL` build arg; `create_admin.py`;
  root `.gitignore` and `.env.example`; bot behind compose profile `bot`; missing pandas and email-validator added.
- **Login fix:** `AuthContext.login()` now loads the profile before returning (it used to need two attempts);
  `Login.tsx` uses the shared `api` client, couriers go to `/courier`.
- **Telegram bot** (automation/) with daily report, low-stock alerts and a button menu, plus a CI/CD workflow
  (.github/workflows/ci-cd.yml). This is for a course assignment: automation project, Docker on an Ubuntu VM,
  Telegram output, architecture diagram (docs/architecture-automation.png).

## Step 2: security and validation. DONE (2a-2f, one commit each), pushed. No schema changes.
Findings from reading the code (file: issue):
1. DONE (2a): `backend/scripts/update_admin.py` deleted; `create_admin.py` covers it. The password stays in GitHub history:
   the user was told to treat it as exposed. The old `Admin Manager` account may still have it; check it was reset or deactivated.
2. DONE (2b): SHA-256 fallback removed from `auth.py`; seed uses bcrypt; `scripts/rehash_seed_users.py` (data only,
   `--dry-run`) converted the courier in the Docker DB. Tests: `tests/test_password_hashing.py`.
3. DONE (2c): config refuses known/short `SECRET_KEY` unless `ALLOW_INSECURE_DEV_SECRET=true`. The user's `.env` had the
   `.env.example` placeholder; they were told to generate a new key. `tests/conftest.py` sets a random test key.
4. DONE (2c): `deps.py` returns 401 + `WWW-Authenticate: Bearer` for every token failure. Tests: `tests/test_token_security.py`.
5. DONE (2d): `backend/app/api/v1/products.py`: the GET list now requires login.
6. DONE (2d): `backend/app/api/v1/customers.py`: customer creation was restricted to admin/employee. Step 3 later let
   couriers create their own customers (assigned to themselves).
7. DONE (2e): `backend/app/services/order_service.py` and `schemas.py`: validate that the customer and source location exist
   (404, not 500) and require at least one item (`OrderCreate.items` min length 1). Note the service flushes the order
   before validating products, so check the order of operations.
8. DONE (2e): Add `POST /orders/{id}/cancel` (admin, employee) using the existing `OrderService.cancel_order`. Guard its missing
   inventory case (it dereferences `None`).
9. DONE (2f): `backend/app/api/v1/inventory.py` `/adjust`: reject `quantity_delta == 0`. The `reason` is prefixed with
   `manual_adjustment: ` and `StockMovement.reason` is String(50), so long reasons fail at the DB. A negative result
   violates a CHECK constraint and returns 500. Check `services/inventory_service.py` and reuse it.
10. DONE: 55 backend tests (run them with the `oil_logistics_test` recipe above).

## Step 3: courier ownership, handovers, audit log. DONE (schema approved by the user 2026-12-20), pushed.
How the business works (from the user): a customer phones THEIR OWN courier; the courier notes the order, confirms it
and loads the goods at the warehouse himself; a warehouse worker notes the load on a paper clipboard; the admin wants
to see and control everything. Couriers do not give each other customers, but a busy courier can hand an ORDER to a
colleague who accepts it. Full decisions: `docs/BUSINESS_RULES.md` section C.
- Migration `c3a9e1f4d2b7`: `customers.courier_id`, `orders.courier_id`, tables `customer_courier_history`,
  `order_handovers`, `order_events`. Applied to the real DB; backup before it: `~/oil-backups/before_step3_migration.sql`.
- Couriers see/act on only their own customers and orders (others' orders answer 404). Endpoints: see `docs/API_DOCUMENTATION.md`.
- Tests: `tests/test_courier_flow.py`; 70 tests total. Order and stock tests must use the seeded admin, because
  temporary users cannot be deleted once orders or movements reference them (the fixture deactivates them).
- Frontend for Step 3 (courier order entry, handovers, load check, history) is done in Step 3b (commit 1fa5ae0).

## Later steps
- Step 4 (next): delivery lifecycle (picked_up, in_transit, delivered/failed) and stock return on failure.
- Step 5: production readiness: HTTPS (Caddy), database backups, pinned dependencies, backend tests in CI, logging.

## Git state to check first
Run `git status` and `git log --oneline -5`.
The folders `step1-patch/` and `login-fix/` must not be in the repo.

## Admin login (kept out of git)
`.env` (gitignored) holds `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`. The password itself lives only there and, hashed, in the
Docker database volume. If the login ever stops working, reset it with one command, nothing to retype:
```bash
cd ~/engine-oil-logistics && set -a && . ./.env && set +a && \
docker compose exec -T -e ADMIN_EMAIL -e ADMIN_PASSWORD -e ADMIN_NAME backend python scripts/create_admin.py
```
Never print or commit the values. `docker compose down -v` deletes the database volume (and all data): do not use `-v`.
