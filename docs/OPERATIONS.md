# Operations

## Configuration

The API reads environment variables (or `backend/.env` in development).

| Variable | Default | Notes |
|---|---|---|
| `ENV` | `development` | `production` enforces strong secrets and PostgreSQL, and hides `/docs` |
| `DATABASE_URL` | SQLite file | `postgresql://user:pass@host:5432/db` in production |
| `JWT_SECRET` | dev value | 32+ random characters. Rotating it signs everyone out |
| `AES_KEY` | dev value | base64 of 32 random bytes. **Back it up separately from the database: without it, encrypted names and contact numbers cannot be read** |
| `JWT_EXPIRE_MINUTES` | 60 | Access token lifetime |
| `REFRESH_EXPIRE_DAYS` | 7 | Refresh session lifetime |
| `BCRYPT_ROUNDS` | 12 | SDD §9.1 minimum |
| `MAX_LOGIN_ATTEMPTS`, `LOCKOUT_MINUTES` | 5, 5 | SDD UC-04 |
| `AUTH_RATE_LIMIT_PER_MINUTE` | 20 | Per IP per auth endpoint |
| `COOKIE_SECURE` | false | Set `true` once served over HTTPS (also enables HSTS) |
| `FRONTEND_ORIGINS` | localhost:5173 | CORS allow-list, comma separated |
| `REDIS_URL` | empty | Enables the shared cache and rate limits |
| `CELERY_BROKER_URL` | empty | Enables the Celery worker and beat. Empty means tasks run inline |
| `ALERT_SWEEP_MINUTES` | 60 | Interval of the scheduled alert sweep |
| `MODEL_DIR` | `ml/artifacts` | Must be shared by the api and worker containers (Compose uses the `models` volume) |
| `WEB_CONCURRENCY` | 4 | gunicorn workers per api container |

## Deploying

1. Fill in `.env` from `.env.example`.
2. `docker compose up -d --build`. The api container applies migrations, seeds the
   parameter defaults and registers models once, then starts gunicorn.
3. Create the first administrator with `docker compose exec api python -m app.cli create-admin --email ...`.
4. Put TLS in front of the `web` service (cloud load balancer, Caddy, Traefik or an nginx
   `listen 443 ssl` block using TLS 1.3), then set `COOKIE_SECURE=true` and
   `PUBLIC_ORIGIN=https://your-domain`, and run `docker compose up -d` again.

Probes: `GET /health` (liveness) and `GET /api/health` (readiness: database, cache, active model).

## Backups and restore

The `backup` service writes `backups/insulin_db-YYYYMMDD-HHMM.dump` daily and keeps 14 days.
Copy that folder off the host. To restore:

```bash
docker compose exec -T db pg_restore -U ir -d insulin_db --clean --if-exists < backups/FILE.dump
```

## Schema changes

1. Edit `backend/app/models.py`.
2. Generate a migration against PostgreSQL:

```bash
cd backend && DATABASE_URL=postgresql://... alembic revision --autogenerate -m "describe change"
```

3. Review the generated file, then run `pytest` (the tests apply every migration to SQLite).
4. Regenerate `database/schema.sql` (the command is in its header).

## Model lifecycle

- **Retrain** from Admin console › AI models › Retrain model, or run
  `docker compose exec api python -m app.cli retrain`. A new version is registered but
  **not** activated.
- **Review** its test accuracy, macro-F1 and cross-validated F1 against the active model.
- **Activate** it in the console. Every API worker picks it up on its next request.
  Re-activating the previous version rolls it back instantly.
- **Failover:** if the active model file cannot be loaded or inference fails, predictions
  fall back to the transparent rule engine and are flagged `used_fallback`. The admin
  overview counts how often this has happened.
- The SDD risk table asks for retraining every quarter.

## Tunable parameters

Admin console › Parameters (stored in `system_settings`): alert noise margin, alert
history window, trend slope threshold, and the fallback engine's Low/High cut-offs.
Changes take effect immediately and are recorded in the audit log.

## Runbook

| Symptom | Check |
|---|---|
| `/api/health` returns 503 | `docker compose logs db api`; is PostgreSQL healthy and reachable? |
| Admin overview shows rising "fallback used" | `docker compose logs api \| grep model`; is the model file present in the `models` volume? Re-activate a known-good version |
| Retrain never finishes | `docker compose logs worker`; is Redis healthy? |
| Users report being signed out | Did `JWT_SECRET` change? Is `COOKIE_SECURE=true` set while serving over plain HTTP? |
| A user is locked out | Admin console › Users › Unlock (also reactivates disabled accounts) |
| Every request has an `X-Request-ID` | Search the api logs for that id to trace one request |
