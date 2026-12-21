# Engine Oil Logistics

Warehouse and distribution system for engine oil. It has two parts:

1. **Web application** (course variant 1): customers, products, stock, orders and couriers. Frontend, backend and PostgreSQL, run on two Ubuntu VMs behind Cloudflare.
2. **Telegram stock bot** (course variant 2, folder `automation/`): sends a daily report and low-stock alerts, and has a button menu.

## The problem
Oil is delivered by couriers. Each courier has their own customers, takes orders by phone, loads the goods at the warehouse and used to write everything in a paper notebook. Orders and stock were unreliable and the admin could not see what was happening. The system records every order, every stock movement and every handover between couriers, and the bot tells the manager when stock is low.

## What it does
- **Login with roles:** admin, employee, courier (JWT, bcrypt passwords).
- **Customers, products, stock:** add, view, change, delete (customers can be deleted only while they have no orders).
- **Orders:** draft → confirmed → dispatched (stock leaves the warehouse) → delivered; cancel before dispatch. Stock is reserved and checked, never negative.
- **Couriers:** every customer belongs to one courier, who only sees their own customers and orders. A busy courier can hand an order to another courier, who accepts or declines it.
- **Audit trail:** every action on an order is logged (who, when, note). The admin can move orders and customers between couriers.
- **Telegram bot:** 09:00 daily report, hourly low-stock alerts (no repeats), menu buttons, and order handling by buttons (create, confirm, dispatch, load check, cancel, history) through the backend API. Only allowed chats get answers.

## Built with
| Part | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy 2, Alembic (migrations), pytest |
| Database | PostgreSQL 15 |
| Frontend | React, TypeScript, Vite, Tailwind CSS (served by nginx) |
| Bot | Python, python-telegram-bot, SQLAlchemy (read-only queries) |
| Run | Docker, Docker Compose |
| Internet | Cloudflare (DNS, HTTPS, Tunnel) |
| CI | GitHub Actions (bot tests, image build) |

## Run it locally (Docker)
```bash
git clone https://github.com/keanumoosev/oil-distribution-management-system.git
cd oil-distribution-management-system
cp .env.example .env        # then edit: password, SECRET_KEY (see the comments inside)
docker compose up -d --build
curl http://localhost:8000/health        # {"status":"ok"}
```
- App: http://localhost:5173 · API docs: http://localhost:8000/docs
- First admin: `docker compose exec backend python scripts/create_admin.py --email you@example.com --password 'A-STRONG-PASSWORD'`
- Demo data (optional): `docker compose exec backend python scripts/seed_synthetic_data.py`
- Bot: `cp automation/.env.example automation/.env`, fill in the token and chat ids, then `docker compose --profile bot up -d`

## Tests
```bash
# backend (needs a migrated, seeded TEST database, never the real one)
cd backend && DATABASE_URL=postgresql://USER:PASS@localhost:5432/oil_logistics_test python -m pytest -q -c ../pytest.ini --rootdir=.
# bot
cd automation && TELEGRAM_BOT_TOKEN=test pytest -q
```

## Deployment on two VMs with Cloudflare
See **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)** (step by step, DNS records explained) and the full diagram of the whole system (web + bot + Cloudflare + Tailscale + GitHub): **[docs/architecture.png](docs/architecture.png)** (source `docs/architecture.svg`). Older single-part diagrams: [web](docs/architecture-web.png), [bot](docs/architecture-automation.png).

| Folder | What |
|---|---|
| `backend/` | FastAPI app, models, migrations, scripts, tests |
| `frontend/` | React app, Dockerfile, nginx config |
| `automation/` | Telegram bot, Dockerfile, tests |
| `deploy/vm1/` | Compose file for the app VM (frontend, backend, Telegram bot, Cloudflare tunnel) |
| `deploy/vm2/` | Compose file for the database VM, backup script |
| `docs/` | Architecture, business rules, API, database schema, changelog, deployment guide, `presentation.pptx` (slides, English, two machines), `teqdimat-az.pptx` (slides, Azerbaijani, one machine), `teqdimat-izah.md` (speaker guide) |
| `docker-compose.yml` | Everything on one machine (development) |

## Security rules we follow
- No passwords, tokens or keys in Git. `.env` is ignored; `.env.example` files show what to set.
- The backend refuses to start with a weak `SECRET_KEY`.
- Permissions are enforced on the backend, not only in the UI.
- In production the database accepts connections from the app VM only; the app VM has no open inbound port (Cloudflare Tunnel).
- The bot answers only the chat ids in `TELEGRAM_CHAT_IDS` and keeps running when something fails.

## Team
| Name | What they did |
|---|---|
| _Kenan Musayev_ | _Backend_ |
| _Ferid Huseynov Novruz_ | _Database_ |
| _Mehemmed Kazimli_ | _Frontend_ |

Everyone should be able to explain every part of the project: ask about any folder above.
