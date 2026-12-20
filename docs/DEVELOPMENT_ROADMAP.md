# Development Roadmap

**Status of this document: PROPOSAL. Nothing below is approved or started.** It was derived from the inspection recorded in `ARCHITECTURE.md`, `BUSINESS_RULES.md` and `DATABASE_SCHEMA.md`, plus the "next phase" notes in `project_status.md`. Per `docs/AGENTS.md`, no code or database change is made until you approve it, and database architecture changes need explicit approval each time.

Marks: **[Done]** already exists in code. **[Proposed]** not built. **[Needs approval]** changes the database schema or an existing API's behaviour.

---

## 0. Where the project stands

**[Done]** Phases 1 to 9 from `project_status.md`: schema and migrations, Excel import, JWT and roles, product / location / inventory / customer / order APIs, order state machine with row locking, React dashboard.

**Partly done:** Phase 10 (courier page): it lists dispatched orders and can mark them delivered. The status flow (picked up, in transit, delivered / failed) is not built.

**Not started:** everything in the customer-ownership and courier-assignment rules (`docs/AGENTS.md` rules 2 to 6), live GPS, user management.

---

## 1. Decisions needed first

**Answered on 2026-12-20 (except 7, GPS); see `BUSINESS_RULES.md` §C. Phase B was built as Step 3.**

1. "Every customer belongs to the company": does this only mean no individual owns a customer?
2. Can a customer exist without a courier, or must one be set at creation?
3. When a customer is reassigned, do **open orders** keep the old courier or move to the new one?
4. Can an admin override the courier on one order? Logged?
5. Which roles may create customers? Today every logged-in user can.
6. Should couriers see only their own orders, or also unassigned ones?
7. Is "GPS" required (live courier location), or is the static map enough?

---

## 2. Phase A: Close security and validation gaps (no schema change)

Small, API-compatible-in-spirit fixes. Items marked ⚠ change behaviour that a client could depend on.

| Item | Why | Notes |
|------|-----|-------|
| [Proposed] Validate customer and location exist on order create; require at least one item | Prevents HTTP 500 and empty orders (O8) | Returns 404 / 422 instead of 500 |
| [Proposed] Make `/inventory/adjust` use `InventoryService`; reject zero delta; widen or shorten the `reason` handling | Fixes I1 to I3 | Reason column length: shortening the text avoids a schema change |
| [Proposed] Add `POST /orders/{id}/cancel` (admin, employee) using the existing service method; guard the missing-inventory case | Cancel is built but unreachable (O5) | |
| [Proposed] Restrict customer create to admin / employee | C5 | ⚠ behaviour change for couriers |
| [Proposed] Require login for `GET /products` | S1 | ⚠ public clients would break; confirm none exist |
| [Proposed] Stop couriers calling `GET /orders` for all orders (interim: deny, until Phase B gives a real filter) | O2 | ⚠ the current courier page depends on this call and would need Phase B at the same time |
| [Proposed] Remove the SHA-256 login fallback after re-hashing seed users with bcrypt | S2 | |
| [Proposed] Require `SECRET_KEY` from the environment; fail startup on the default | S3 | |
| [Proposed] Remove hard-coded credentials from `scripts/update_admin.py`; rotate any password that was used with it | S4 | Treat the committed password as exposed |
| [Proposed] Return 401 for all token failures | S5 | |
| [Proposed] Redirect couriers to `/courier` after login | O4 | Frontend only |

---

## 3. Phase B: Customer ownership and courier assignment  **[Needs approval]**

Implements rules 2 to 6. The schema options below are a sketch to review, not a decision.

**Proposed structure (for discussion):**
- `customers.assigned_courier_id` → `users.id` (current primary courier).
- `customer_courier_assignments`: history table with customer, courier, assigned-by, assigned-at, ended-at, reason. Every reassignment closes the previous row and opens a new one in one transaction. Nothing is overwritten.
- `orders.courier_id`: courier copied from the customer **when the order is created**, so the order keeps its own record if the customer is later reassigned (this is the answer to open question 3, unless you choose otherwise).
- Populate the existing `deliveries.courier_id` and `assigned_at`.

**Proposed behaviour:**
- `PATCH /customers/{id}/courier`: admin only; validates the target user has role `courier` and is active; writes history.
- `GET /orders` for a courier returns only that courier's orders; `POST /orders/{id}/deliver` rejects other couriers with 403 (rule 5), enforced in the backend.
- Dedicated `GET /couriers/me/deliveries` for the courier app.
- Backfill plan for existing customers and orders (they currently have no courier).
- Response models gain courier fields (additive, so existing clients keep working).

---

## 4. Phase C: Delivery lifecycle

**[Proposed]**
- Use the existing, unused delivery statuses (`assigned`, `picked_up`, `in_transit`, `delivered`, `failed`, `returned_pending_inspection`) and set `assigned_at / dispatched_at / delivered_at`.
- Endpoints for the courier to move a delivery through its states; record who and when.
- Define what happens to stock when a delivery fails or is returned (today there is no reverse flow; `returned_pending_inspection` implies one was intended).
- Decide whether `deliveries` becomes strictly one per order (unique constraint) [Needs approval].
- Record reservation and release in the stock audit trail (rule 8). [Needs approval if it requires a new movement type or column]

---

## 5. Phase D: Frontend completion

**[Proposed]**
- Real order form (customer, warehouse, items) replacing "Create Sample Order".
- Customer create / edit form; show assigned courier (after Phase B).
- Working "Adjust Stock" dialog.
- Order cancel button; delivered / cancelled badges.
- API URL from an environment variable instead of the hard-coded `http://localhost:8000`.
- Pagination and filters on orders, customers, inventory.

---

## 6. Phase E: Deployment and test reliability

**[Proposed]**
- Make compose and settings agree: one variable name, matching credentials and database name (D1).
- Fix the database driver mismatch between `config.py` and `requirements.txt` (D2); add `pandas` (D3).
- Run Alembic in the container start-up instead of `create_all()`, so check constraints exist (D4); add them to the models as well so tests see them.
- Add a root `.gitignore`; remove `project.zip`, `__pycache__`, `.pytest_cache` from the repository (D7).
- Test database isolation (separate DB or transaction rollback per test) so tests do not mutate real data.
- Rename `tests/test_excel_importer` to `.py` so it is collected; move `pytest.ini` next to the tests or fix its paths.
- New tests: courier cannot read or deliver other couriers' orders; cancel; insufficient stock; concurrent dispatch; role denial on every route; customer reassignment history.
- Fix the Excel importer SKU (replace `hash()` with a stable digest) so re-imports update instead of duplicating. Existing generated SKUs need a migration plan. [Needs approval]

---

## 7. Phase F: Later / optional (scope unknown)

| Feature | State |
|---------|-------|
| Live courier GPS (position capture, storage, map) | Not started; today only static coordinates exist. Needs a product decision and a position table. |
| User management API and UI (create, deactivate, reset password) | Not started |
| Reports (sales, stock movement, courier performance), invoices, payments | Not referenced in the code; not part of any stated rule |
| Refresh tokens, login throttling, audit log of admin actions | Not started |

---

## 8. Suggested order and dependencies

1. Answer the decisions in §1.
2. Phase A (independent, lowest risk). Hold the "courier cannot list orders" item until Phase B so the courier page keeps working.
3. Phase B (blocks the rule 2 to 6 work, and the permission fix for O1 / O2).
4. Phase C and D in parallel once B lands.
5. Phase E can start at any time; the compose / config and driver fixes are worth doing early.
6. Phase F only on request.

Each approved change will follow the AGENTS.md procedure: explain first, change only what was approved, list modified files, report tests run, report remaining problems, and update `CHANGELOG.md`.
