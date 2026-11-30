# All Services

A commercial on-demand marketplace that connects consumers with verified service
providers across **six verticals** — Drivers, Barbers, Carpenters, Electricians,
Lawyers, and Daily Labourers. It ships a bookings/state-machine, payments with
invoices & refunds, two-way messaging, provider payouts, verification, and a
staff analytics dashboard.

- **Backend:** Django 5.1+ / Django REST Framework, JWT auth, OpenAPI (drf-spectacular)
- **Frontend:** React 18 (Create React App), React Router, Axios
- **Database:** SQLite (dev) or PostgreSQL (production)
- **Deploy:** Docker / docker-compose, gunicorn + whitenoise, nginx

---

## Features

| Area | What's included |
| --- | --- |
| **Marketplace** | 6 service verticals, provider profiles, availability toggle, verification badges |
| **Booking** | Service-specific booking forms, a shared status state machine (pending → confirmed → in_progress → completed / cancelled), ownership scoping |
| **Reviews** | Post-completion reviews, auto-updated provider ratings, rating histogram on provider pages |
| **Search** | Free-text search, city, min-rating, price range, verified-only, ordering, and **"near me"** distance search (Haversine) |
| **Payments** | Initiate → capture → refund, platform commission split, printable HTML invoices, mock & Razorpay gateways, Razorpay webhook |
| **Wallet & Coupons** | Consumer wallet (top-up, ledger, spend at checkout), flat/percent coupons with limits, auto-refund of wallet/coupon on refund |
| **Saved providers** | Consumers bookmark providers and rebook quickly |
| **Messaging** | 1:1 consumer ↔ provider chat threads, read receipts/unread counts, in-app + email notifications |
| **Payouts** | Provider payout accounts (UPI / bank), derived balance ledger, withdrawal requests with staff approval workflow |
| **Analytics** | Staff-only dashboard: revenue, commission, bookings, users, 6-month trend, per-service breakdown, top providers |
| **Notifications** | In-app notification centre with unread counts, email dispatch, category tags |
| **Ops** | Health probe, structured logging, throttling, OpenAPI docs, seed command, Docker, CI |

---

## Project structure

```
AllServices.project/
├── backend/                     # Django project
│   ├── allservices/             # settings + root urls
│   ├── accounts/                # custom User, auth, providers, verification, shared base models/views
│   ├── drivers/ barbers/ carpenters/ electricians/ lawyers/ labourers/   # service apps
│   ├── payments/                # payments, gateways, invoices, payouts helpers
│   ├── messaging/               # conversations + messages
│   ├── payouts/                 # payout accounts + withdrawal requests
│   ├── wallet/                  # wallet, coupons & redemptions
│   ├── favorites/               # saved providers
│   ├── notifications/           # in-app + email notifications
│   ├── analytics/               # staff analytics aggregation
│   └── Dockerfile, requirements.txt, .env.example
├── frontend/                    # React app
│   └── src/{pages,components,context,api,config}
├── docker-compose.yml
└── .github/workflows/ci.yml
```

Each service app is self-contained: it owns its `Profile`, `Booking` and
`Review` models (inheriting abstract bases in `accounts/base_models.py`) and its
views inherit the shared behaviours in `accounts/base_views.py`.

---

## Quick start (local, no Docker)

### Backend

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate   |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # optional — sensible defaults apply
python manage.py migrate
python manage.py seed               # sample providers, consumer + admin
python manage.py runserver
```

API root: `http://localhost:8000` — docs at `/api/schema/swagger-ui/`.

### Frontend

```bash
cd frontend
npm install
npm start                           # http://localhost:3000 (proxies /api → :8000)
```

### Seeded logins

| Role | Username | Password |
| --- | --- | --- |
| Consumer | `testconsumer` | `password123` |
| Provider (driver) | `rajan_driver` | `password123` |
| Admin (staff) | `admin` | `admin123` |

Staff users can open the analytics dashboard at `/analytics`.

---

## Docker

```bash
docker compose up --build
```

- Frontend: http://localhost:8080
- Backend API: http://localhost:8000
- PostgreSQL is provisioned automatically; migrations + collectstatic run on start.

Override settings (e.g. live keys) via a root `.env` file consumed by compose:

```dotenv
SECRET_KEY=...
GATEWAY_MODE=razorpay
RAZORPAY_KEY_ID=...
RAZORPAY_KEY_SECRET=...
PLATFORM_FEE_PERCENT=12
```

---

## Environment variables

See `backend/.env.example`. Highlights:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | dev value | Django secret — **set in production** |
| `DEBUG` | `True` | Debug mode |
| `ALLOWED_HOSTS` | `*` | Comma-separated hosts |
| `DATABASE_URL` | *(unset → SQLite)* | `postgres://user:pass@host:5432/db` |
| `CORS_ALLOWED_ORIGINS` | localhost:3000 | Allowed browser origins |
| `PLATFORM_FEE_PERCENT` | `10` | Commission taken per payment |
| `GATEWAY_MODE` | `mock` | `mock` or `razorpay` |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | — | Required when `GATEWAY_MODE=razorpay` |
| `FRONTEND_URL` | `http://localhost:3000` | Base URL used in password-reset emails |

---

## API overview

| Namespace | Purpose |
| --- | --- |
| `/api/auth/` | register, profile, provider profile, password change/reset, verification, providers |
| `/api/{service}/` | `drivers`, `barbers`, `carpenters`, `electricians`, `lawyers`, `labourers` — each with `providers/`, `bookings/`, `reviews/` |
| `/api/payments/` | initiate, capture, refund, invoice, Razorpay webhook |
| `/api/payouts/` | summary, account, withdrawals (+ staff `decide`) |
| `/api/messaging/` | conversations, messages, unread-count |
| `/api/wallet/` | wallet balance + ledger, `topup/`, `coupons/validate/` |
| `/api/favorites/` | saved providers list, `status/`, delete |
| `/api/notifications/` | list, unread-count, mark-all-read |
| `/api/analytics/overview/` | staff platform metrics |
| `/api/health/` | liveness/readiness probe |
| `/api/schema/` | OpenAPI 3 schema (Swagger UI + ReDoc) |

Full interactive docs: `GET /api/schema/swagger-ui/`.

Provider list query params (all optional): `search`, `city`, `min_rating`,
`min_price`, `max_price`, `verified`, `ordering` (`rating|price_asc|price_desc|experience|newest`),
and geo `lat`, `lng`, `radius_km`.

---

## Testing

```bash
cd backend
python manage.py test          # 100 tests across auth, the 6 service verticals, payments, payouts, messaging, wallet, favorites, analytics
```

The suite uses SQLite and the `mock` payment gateway, so no external services
are required. It runs with a fast password hasher and throttling disabled so the
whole suite finishes in a few seconds. CI (`.github/workflows/ci.yml`) runs the
Django tests plus a production frontend build on every push/PR.

---

## Production notes

- Set `DEBUG=False`, a strong `SECRET_KEY`, real `ALLOWED_HOSTS` and a managed
  PostgreSQL via `DATABASE_URL`.
- With `DEBUG=False` the security hardening block activates (HSTS, secure
  cookies, SSL redirect). Set `SECURE_ENABLED=False` only for local HTTP
  deployments, or `USE_X_FORWARDED_PROTO=1` behind a TLS-terminating proxy.
- Serve with gunicorn + whitenoise (as the backend image does) or nginx.
- Configure real email via `EMAIL_*` (defaults to console backend).
