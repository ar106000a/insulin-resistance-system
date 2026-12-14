# IR Detect: AI-Based Early Insulin Resistance Detection System

FYP · Maheen Bukhari · BS Computer Science (2023–2027), IUB
Supervisor: Prof. Dr. Imran Sarwar Bajwa

A web platform that estimates insulin-resistance risk (Low / Medium / High) from age,
BMI, fasting glucose and family history; analyses diet, activity and sleep; produces
prioritised recommendations; tracks history and trends; and raises smart alerts when
risk escalates. Health administrators manage AI models and parameters from an admin
console. **Risk analysis only, not a medical diagnosis.**

Built to the project SRS and SDD. Every functional requirement, use case and SDD
component is traced to code and tests in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Features

| Patients | Health administrators |
|---|---|
| Registration and login with lockout after 5 failures | Aggregated statistics (no patient-level health data) |
| AI risk prediction with explanation and class probabilities | AI model registry: compare versions, activate, retrain |
| Lifestyle impact report (diet, activity, sleep) | Tune alert and trend parameters live |
| Personalised, prioritised recommendations | User management (disable, unlock) |
| History with trend chart, insights and PDF reports | Security audit log |
| Smart escalation alerts with noise filter | System health: database, cache, task queue |
| Profile, password change, data export, account deletion | |

## Stack (SDD §3.2, §10)

| Layer | Technology |
|---|---|
| Presentation | React 18, TypeScript, Vite, Recharts (code-split, lazy-loaded) |
| API gateway | FastAPI on gunicorn/uvicorn, Pydantic validation |
| AI engine | scikit-learn (LogisticRegression / RandomForest / GradientBoosting, 5-fold CV), versioned model registry, rule-based failover |
| Data | PostgreSQL 16, SQLAlchemy 2, Alembic migrations, native enum types |
| Async + cache | Celery + Redis: scheduled alert sweep, model retraining, 10-min prediction cache |
| Security | JWT access tokens (1 h) + rotating httpOnly refresh tokens with reuse detection, bcrypt (cost 12), AES-256-GCM PII encryption, RBAC, rate limiting, audit log, CSP and security headers |
| Delivery | Docker Compose (nginx, api, worker, beat, PostgreSQL, Redis, nightly backups), GitHub Actions CI |

## Run it with Docker (recommended)

```bash
cp .env.example .env
```

Edit `.env` and set `POSTGRES_PASSWORD`, `JWT_SECRET` and `AES_KEY` (the file shows the
commands that generate them). Then:

```bash
docker compose up -d --build
```

```bash
docker compose exec api python -m app.cli create-admin --email you@example.com
```

Open http://localhost:8080. Optional demo data (a patient with six months of history):

```bash
docker compose exec -e ENV=development api python seed_demo.py
```

Demo logins: `demo@insulin.app` / `Demo@1234` (patient) and `admin@insulin.app` / `Admin@1234` (admin).
Change or remove these before anyone else can reach the server.

## Run it for development

On Windows, follow [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md).

Backend (Python 3.11 or 3.12, SQLite by default; set `DATABASE_URL` in `backend/.env` for PostgreSQL):

```bash
cd backend && python3.11 -m venv venv && source venv/bin/activate && pip install -r requirements-dev.txt
```

```bash
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --reload-dir app --port 8000
```

Frontend (Node 20; proxies `/api` to port 8000):

```bash
cd frontend && npm install && npm run dev
```

On Windows, activate the venv with `venv\Scripts\Activate.ps1`. The full walkthrough is in
[docs/STEP_BY_STEP_GUIDE.md](docs/STEP_BY_STEP_GUIDE.md).

## Quality gates

```bash
cd backend && source venv/bin/activate && ruff check app tests migrations && pytest
```

63 API and unit tests, 93% line coverage (CI fails below 80%, SDD NFR-06). CI also runs the
migrations up, down and up again on PostgreSQL, builds the frontend, and builds both images.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): architecture, SRS/SDD traceability, security, NFR status
- [docs/OPERATIONS.md](docs/OPERATIONS.md): configuration, deployment, backups, model lifecycle, runbook
- [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md): run the demo on a Windows laptop (Python 3.12), no Docker
- [docs/STEP_BY_STEP_GUIDE.md](docs/STEP_BY_STEP_GUIDE.md): first-time setup on Windows or macOS
- [docs/DESIGN.md](docs/DESIGN.md): UI design system
- [docs/VIVA_PREP.md](docs/VIVA_PREP.md): pitch, AI methodology, examiner Q&A
- [database/schema.sql](database/schema.sql): PostgreSQL DDL generated from the migrations
