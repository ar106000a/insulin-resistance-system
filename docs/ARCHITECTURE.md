# Architecture and traceability

How the implementation realises the SRS and SDD, and where each requirement lives in the code.

## 1. Runtime architecture (SDD §3, §10)

```
Browser (React SPA)
   │ HTTPS
   ▼
nginx (web) ── static SPA, CSP + security headers, reverse proxy /api
   │
   ▼
FastAPI (api, gunicorn × N workers) ── auth, validation, business logic
   │            │                    │
   │            │                    └── PredictionEngine ← active model from the registry
   │            ▼                                          (ml/artifacts/models/<version>/)
   │         Redis ── prediction cache (10 min TTL), auth rate limits, Celery broker
   │            ▲
   │            └── Celery worker (model retraining, alert checks)
   │                Celery beat   (scheduled alert sweep, default hourly)
   ▼
PostgreSQL 16 ── users, health records, lifestyle, recommendations, alerts,
                 AI models, refresh tokens, audit logs, system settings
   ▲
backup ── nightly pg_dump, 14-day retention
```

Without `REDIS_URL` / `CELERY_BROKER_URL` the API uses an in-process cache and runs tasks
inline, so local development needs nothing but Python and Node.

## 2. Code map

```
backend/
  app/
    main.py              app factory: middleware (request id, timing, security headers), routers, health
    config.py            pydantic-settings; refuses unsafe production config
    database.py          engine, pooling, session dependency
    models.py            ORM = SDD ERD (+ refresh_tokens, audit_logs, system_settings)
    security_types.py    AES-256-GCM EncryptedString column type
    security.py          bcrypt, JWT access tokens, refresh-token rotation with reuse detection
    deps.py              current user, require_admin (RBAC), auth rate limiting
    cache.py             Redis or in-memory TTL cache
    worker.py            Celery app: ir.sweep_alerts, ir.retrain_model
    cli.py               create-admin, migrate, sweep-alerts, retrain
    routers/             auth + account, prediction, lifestyle, history, alerts, dashboard, admin
    services/            prediction_engine, model_registry, lifestyle_analyzer,
                         recommendation_service, history_manager, alert_system,
                         report_generator, settings_store, audit
  migrations/            Alembic (source of truth for the schema)
  tests/                 pytest: API, security, admin, unit (93% coverage)
ml/
  train_model.py         dataset → IR label → 3 candidates × 5-fold CV → versioned artifact
  data/pima_raw.csv      Pima Indians Diabetes Dataset (NIDDK)
  artifacts/models/      one folder per trained version: model.joblib + metrics.json
frontend/src/
  api/client.ts          axios; in-memory access token; single-flight refresh on 401
  context/AuthContext    session restore from refresh cookie
  pages/                 Login, Register, Dashboard, Assessment, Lifestyle, History,
                         Alerts, Profile, Admin (all lazy-loaded)
```

## 3. Functional requirements → use case → component → code → tests

| SRS | UC | SDD component | Backend | Frontend | Tests |
|---|---|---|---|---|---|
| FR-PR-06 Registration | UC-04 | AuthService, UserDB | `routers/auth.py::register`, `schemas.RegisterIn` | `Register.tsx` | `test_auth.py` register, duplicate, validation, weak password |
| FR-PL-07 Login | UC-04 | AuthService, JWT module | `routers/auth.py::login/refresh/logout`, `security.py` | `Login.tsx`, `api/client.ts` | wrong password, lockout, rotation, reuse detection, rate limit |
| FR-RP-01 Risk Prediction | UC-01 | PredictionEngine, AI model | `services/prediction_engine.py`, `routers/prediction.py` | `Assessment.tsx` | low/high, validation, cache, fallback, 503 |
| FR-LA-02 Lifestyle Analysis | UC-02 | LifestyleAnalyzer, ReportGenerator | `services/lifestyle_analyzer.py`, `routers/lifestyle.py` | `Lifestyle.tsx` | report, defaults, ownership |
| FR-RS-03 Recommendations | UC-02 | RecommendationService | `services/recommendation_service.py` | `RecommendationList` | diet ranked above exercise when sugar is high; general guidelines |
| FR-HT-04 History Tracking | UC-03 | HistoryManager | `services/history_manager.py` (trend, insights) | `History.tsx`, `TrendChart.tsx` | trend, chart data, empty state |
| FR-PH-08 History Management | UC-03 | HistoryManager, ReportGenerator | `routers/history.py` (report, PDF, delete) | `History.tsx` | PDF, ownership, delete |
| FR-SA-05 Smart Alerts | UC-05 | AlertSystem, Scheduler | `services/alert_system.py`, `worker.py` (beat sweep) | `Alerts.tsx`, navbar badge | escalation, noise filter, idempotent sweep |
| §2.3 Health Administrators | — | — | `routers/admin.py`, `settings_store.py`, `model_registry.py` | `Admin.tsx` | RBAC 403, stats, models, settings, users, audit |

## 4. Data design (SDD §8, §9)

| SDD entity | Table | Notes |
|---|---|---|
| USER | `users` | UUID PK; `name` and `contact_number` AES-256-GCM ciphertext; bcrypt hash; role enum; lockout fields |
| HEALTH_RECORD | `health_records` | index `(user_id, created_at)` for history and trends |
| LIFESTYLE_DATA | `lifestyle_data` | diet and activity enum types |
| RECOMMENDATION | `recommendations` | index `record_id` |
| ALERT | `alerts` | index `(user_id, triggered_at)`; unique `record_id` prevents duplicate alerts |
| AI_MODEL | `ai_models` | registry of trained versions; exactly one active |
| (supporting) | `refresh_tokens`, `audit_logs`, `system_settings` | session rotation, audit trail, admin-tunable parameters |

All primary keys are UUID v4, foreign keys cascade on delete, timestamps are `timestamptz`
in UTC, and controlled vocabularies are native PostgreSQL enum types (SDD §9.1).

## 5. Security design (SDD §11)

| Threat | Mitigation in code |
|---|---|
| Unauthorised access | JWT access tokens (1 h, `type=access`), per-request user check, ownership check on every record, RBAC for `/api/admin` |
| Brute force | 5 failures → 5-minute lockout; per-IP rate limit on auth endpoints; equal-time response for unknown e-mails |
| Session hijack | Refresh tokens are opaque, stored hashed, rotated on every use, sent only as an `httpOnly; SameSite=Strict` cookie scoped to `/api/auth`; replaying a used token revokes the whole session family; password change signs out every device |
| Data at rest | AES-256-GCM on PII columns; bcrypt (cost 12) for passwords; production refuses to start with default keys |
| Data in transit | Terminate TLS 1.3 at the load balancer or nginx; `COOKIE_SECURE=true` adds `Secure` cookies and HSTS |
| SQL injection | SQLAlchemy ORM with bound parameters only; Pydantic validation first |
| XSS and clickjacking | Strict CSP, `X-Frame-Options: DENY`, `nosniff`; access token never touches localStorage |
| PHI caching | `Cache-Control: no-store` on every API response |
| Accountability | `audit_logs`: logins, failures, lockouts, predictions, report downloads, exports, deletions, admin actions |
| Data rights | Self-service export (JSON) and account deletion that cascades every health record |

## 6. Non-functional requirements (SDD §12): status

| NFR | Target | Status |
|---|---|---|
| NFR-01 Performance | < 3 s | Measured: a prediction takes tens of ms end to end (the response includes `processing_ms`); identical inputs are cached |
| NFR-02 Reliability | ≥ 99.9% | Health and readiness probes, container restart policies, model failover to rules, Celery retries with acks-late, nightly backups. Uptime itself depends on the hosting |
| NFR-03 Security | AES-256, TLS 1.3 | AES-256-GCM implemented; TLS is terminated in front of nginx (see OPERATIONS.md) |
| NFR-04 Scalability | 500 concurrent users | Stateless API (scale `WEB_CONCURRENCY` or replicas), pooled DB connections, Redis cache. Not load-tested yet |
| NFR-05 Usability | Assessment in < 5 min | Single short form, live BMI preview, inline validation, mobile layout, keyboard and screen-reader labels |
| NFR-06 Maintainability | ≥ 80% coverage | 93% (enforced in CI) |
| NFR-07 Portability | Latest two versions of major browsers | Standard ES2020 SPA, no browser-specific APIs |

## 7. Deliberate design choices

- **Inference runs inside the API process, not a separate model server.** The model is
  under 1 MB and predicts in under a millisecond, so a network hop would only add
  latency. Training already runs in the separate Celery worker, and the registry is
  file-based, so moving inference out later means wrapping `prediction_engine.predict`.
- **Alerts are evaluated inline and by a scheduled sweep.** Inline evaluation gives the
  on-screen alert that UC-05 requires immediately. The beat sweep is the SDD scheduler and
  catches anything missed. Evaluation is idempotent (unique `record_id`).
- **Kubernetes manifests are not included.** The Compose file defines the same services the
  SDD lists; the images are stateless and use health checks, so they can be deployed to
  Kubernetes as-is.
