# Step-by-step setup guide

Two ways to run the system. **Option A (Docker)** gives the full production stack in about
10 minutes. **Option B (local development)** is better while changing code. Windows commands
are shown first, macOS/Linux second.

---

## Option A: Docker (full stack)

### A1. Install Docker Desktop
Download it from docker.com, install it, start it, and wait until it shows "Engine running".

### A2. Configure secrets
In the project folder, copy `.env.example` to `.env`. Then generate three secrets with
Python and paste them into `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(24))"
```

That value is for `POSTGRES_PASSWORD`. Run the same command with `48` instead of `24` for `JWT_SECRET`. For `AES_KEY`:

```bash
python -c "import os,base64; print(base64.b64encode(os.urandom(32)).decode())"
```

Store `AES_KEY` somewhere safe. Without it, encrypted names and contact numbers cannot be read.

### A3. Start everything

```bash
docker compose up -d --build
```

The first build takes a few minutes. Check the services:

```bash
docker compose ps
```

`api`, `db`, `redis` and `web` should all show "healthy" or "Up".

### A4. Create your admin account and (optionally) demo data

```bash
docker compose exec api python -m app.cli create-admin --email you@example.com
```

```bash
docker compose exec -e ENV=development api python seed_demo.py
```

### A5. Use it
Open **http://localhost:8080**. Log in as `demo@insulin.app` / `Demo@1234` to see a
patient with six months of history, or as your admin account to open the Admin console.

To stop the stack (your data is kept):

```bash
docker compose down
```

---

## Option B: Local development

Needs Python **3.11 or 3.12** and Node **20**. On a Windows laptop, [WINDOWS_SETUP.md](WINDOWS_SETUP.md) is the shortest path. PostgreSQL is optional: without it, SQLite is used.

### B1. Backend

```bash
cd backend
python3.11 -m venv venv
```

On Windows use `py -3.12 -m venv venv` (or `py -3.11`). Name the version explicitly: a plain `python3` may be a newer
version (e.g. 3.15) that has no prebuilt scientific packages, and pip then fails trying to
compile scipy. If that happened, delete the `venv` folder and recreate it.

Activate the virtual environment: `venv\Scripts\Activate.ps1` on Windows, `source venv/bin/activate` on macOS/Linux. Then:

```bash
pip install -r requirements-dev.txt
```

Optional: copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` to your
PostgreSQL database.

```bash
python seed_demo.py
```

```bash
uvicorn app.main:app --reload --reload-dir app --port 8000
```

API docs are at http://localhost:8000/docs. The database schema is created automatically
by migrations.

### B2. Frontend (second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

### B3. Tests

```bash
cd backend
pytest
```

You should see `63 passed` and coverage around 93%.

### B4. Retrain the AI model (optional)

```bash
python ml/train_model.py
```

Run it from the project root with the backend venv active. It prints cross-validated results for three algorithms and saves a new
version under `ml/artifacts/models/`. Restart the API (or use Admin › AI models) and
activate the new version.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `docker compose up` says a variable is required | `.env` is missing or a value is empty (see A2) |
| Port 8080 already in use | Set `HTTP_PORT=8081` in `.env` |
| `pip install` tries to compile numpy or scipy | You're on Python 3.13 or newer. Recreate the venv with 3.11 or 3.12 (`py -3.12 -m venv venv` on Windows) |
| PowerShell refuses to activate the venv | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Login works, then you are logged out on refresh | In production over plain HTTP, set `COOKIE_SECURE=false` |
| "Account temporarily locked" | Wait 5 minutes, or unlock the account in Admin › Users |
| Frontend shows "Cannot reach the server" | Is the API running on port 8000 (dev) or is the `api` container healthy? |
