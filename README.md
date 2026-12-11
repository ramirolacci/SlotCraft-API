# SlotCraft API

> Production-ready, multi-business booking and scheduling REST API built with **Python 3.12**, **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, and **PostgreSQL**.

Designed to power appointment-based businesses (barbershops, clinics, studios, sports courts) with **UTC-safe timezone handling**, **dynamic slot calculation**, **concurrency-safe double-booking prevention**, **Argon2id + JWT RBAC**, **sliding-window rate limiting**, and **structured observability**.

---

## Key Engineering Highlights

- **Layered Clean Architecture:** Clear separation of concerns across `routers` (HTTP), `schemas` (Pydantic v2 contracts), `services` (business rules), `models` (SQLAlchemy 2.0 ORM), and `core` (security, middleware, error handling).
- **UTC-Safe Scheduling & IANA Timezones:** Businesses operate in their own validated IANA timezone (e.g. `America/Argentina/Buenos_Aires`), while all appointments are persisted strictly in UTC and exposed in both UTC and local business time.
- **Double-Booking Prevention:** Uses PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) on the parent business record plus strict interval overlap detection (`existing.starts_at < ends_at AND existing.ends_at > starts_at`) and composite indexing on `(business_id, starts_at, ends_at, status)`.
- **Financial & Data Integrity:** Prices stored as `NUMERIC(10, 2)` (`Decimal`, never `float`), UUID primary keys, and database-level `CheckConstraint`s (`ends_at > starts_at`, `price >= 0`, valid roles/statuses).
- **Security & RBAC:** Passwords hashed with **Argon2id** (`pwdlib`), stateless **JWT** auth (`PyJWT`), OAuth2 Swagger integration, and role-based access control (`owner`, `client`, `admin`) with strict cross-tenant isolation.
- **Production Hardening:** Sliding-window IP rate limiting (`429` + `Retry-After`), `X-Request-ID` correlation & `X-Process-Time-Ms` latency headers, uniform JSON error envelope, Docker multi-service setup, and GitHub Actions CI.

---

## Architecture

```text
app/
├── main.py                  # App factory, lifespan, middleware chain, exception handlers
├── core/
│   ├── config.py            # Typed pydantic-settings + cloud Postgres URL normalization
│   ├── security.py          # Argon2id hashing & JWT signing/verification
│   ├── middleware.py        # X-Request-ID, latency logging & sliding-window rate limiter
│   ├── rate_limit.py        # Thread-safe sliding-window limiter
│   ├── exceptions.py        # Uniform JSON error envelope (400/401/403/404/409/422/429/500)
│   └── datetime_utils.py    # Cross-dialect UTC normalization
├── db/
│   ├── base.py              # DeclarativeBase + deterministic naming convention + mixins
│   └── session.py           # Dual SQLite/PostgreSQL engine & scoped session dependency
├── models/                  # SQLAlchemy 2.0 ORM: User, Business, Service, AvailabilityRule, Appointment
├── schemas/                 # Pydantic v2 request/response DTOs & validators
├── services/                # Domain logic (auth, businesses, slot engine, booking engine)
└── api/
    ├── deps.py              # get_current_user & require_roles RBAC factory
    └── v1/routers/          # Versioned REST endpoints (/api/v1/*)
```

---

## API Endpoints (`/api/v1`)

| Module | Method & Path | Access | Description |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /health` | Public | API status + live database connectivity check (`SELECT 1`) |
| **Auth** | `POST /auth/register` | Public | Register a `client` or `owner` account |
| **Auth** | `POST /auth/login` | Public | Authenticate with JSON credentials (returns Bearer JWT) |
| **Auth** | `POST /auth/token` | Public | OAuth2 password flow for Swagger UI **Authorize** button |
| **Auth** | `GET /auth/me` | Auth | Get current authenticated user profile |
| **Businesses** | `POST /businesses` | `owner` / `admin` | Create a business with IANA timezone & cancellation policy |
| **Businesses** | `GET /businesses` | Public | Search & paginate active businesses |
| **Businesses** | `GET /businesses/{id}` | Public | Get business details |
| **Businesses** | `PATCH /businesses/{id}` | Owner / `admin` | Update business settings |
| **Services** | `POST /businesses/{id}/services` | Owner / `admin` | Create a bookable service (duration & `Decimal` price) |
| **Services** | `GET /businesses/{id}/services` | Public | List services for a business |
| **Services** | `PATCH /businesses/{id}/services/{service_id}` | Owner / `admin` | Update a service |
| **Availability** | `POST /businesses/{id}/availability` | Owner / `admin` | Add weekly recurring schedule window (overlap-checked) |
| **Availability** | `GET /businesses/{id}/availability` | Public | List business weekly availability rules |
| **Availability** | `DELETE /businesses/{id}/availability/{rule_id}` | Owner / `admin` | Remove an availability rule |
| **Slots** | `GET /businesses/{id}/slots` | Public | Compute available UTC & local slots for a service + date |
| **Appointments** | `POST /businesses/{id}/appointments` | Auth | Book an appointment (concurrency & overlap protected) |
| **Appointments** | `GET /appointments` | Auth | List appointments (scoped by role, filterable & paginated) |
| **Appointments** | `GET /appointments/{id}` | Client / Owner | Get appointment details |
| **Appointments** | `POST /appointments/{id}/cancel` | Client / Owner | Cancel appointment (enforces notice window for clients) |
| **Appointments** | `POST /appointments/{id}/reschedule` | Client / Owner | Reschedule appointment safely without double-booking |

---

## Quick Start (Local Development)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install application + dev tools
pip install -e ".[dev]"

# 3. Configure environment variables
Copy-Item .env.example .env

# 4. Run database migrations
alembic upgrade head

# 5. (Optional) Seed demo barbershop data
python scripts/seed_demo.py

# 6. Start development server
uvicorn app.main:app --reload
```

- **Developer Portal:** `http://127.0.0.1:8000/`
- **Scalar API Reference (Modern UI):** `http://127.0.0.1:8000/reference`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## Run with Docker Compose (API + PostgreSQL 16)

```bash
docker compose up --build
```

This starts PostgreSQL 16 with healthchecks, runs `alembic upgrade head` automatically, and serves the API at `http://localhost:8000/docs`.

---

## One-Click Cloud Deploy (Render)

This repository includes a [render.yaml](render.yaml) Blueprint that provisions:
1. A managed **PostgreSQL** database (`slotcraft-db`)
2. The containerized **SlotCraft API** web service (`slotcraft-api`) with automatic migrations, health checks (`/api/v1/health`), and an auto-generated `SECRET_KEY`.

In Render Dashboard: **New + → Blueprint → Connect this GitHub repository → Apply**.

---

## Testing & Code Quality

```powershell
# Run full test suite (19 unit & integration tests)
pytest

# Run linter
ruff check .

# Verify migration reversibility
alembic downgrade base
alembic upgrade head
```
