# Changelog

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
