"""
FastAPI application (SDD §3: API Gateway layer).

    uvicorn app.main:app --reload --port 8000      # development
    API docs: http://localhost:8000/docs
"""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .cache import cache
from .config import BACKEND_DIR, settings
from .database import Base, SessionLocal, engine
from .routers import admin, alerts, auth, dashboard, history, lifestyle, prediction
from .services import model_registry, settings_store

logging.basicConfig(level=settings.LOG_LEVEL,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("app")


def run_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
    command.upgrade(cfg, "head")


def bootstrap() -> None:
    if settings.AUTO_MIGRATE:
        run_migrations()
    else:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        settings_store.seed_defaults(db)
        model_registry.sync(db)
        active = model_registry.active(db)
        log.info("active model: %s", active.version if active else "NONE (rule fallback)")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.BOOTSTRAP_ON_STARTUP:
        bootstrap()
    log.info("API ready | env=%s db=%s cache=%s", settings.ENV,
             settings.DATABASE_URL.split("@")[-1], cache.kind)
    yield


app = FastAPI(
    title="AI-Based Early Insulin Resistance Detection System",
    description=("Risk prediction, lifestyle analysis, recommendations, history and smart "
                 "alerts. Provides risk analysis only, NOT a medical diagnosis."),
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None if settings.ENV == "production" else "/docs",
    redoc_url=None,
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",  # PHI must not be cached by browsers/proxies
}


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error id=%s path=%s", request_id, request.url.path)
        response = JSONResponse(status_code=500, content={
            "detail": "An unexpected error occurred. Please try again.",
            "request_id": request_id})
    elapsed = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-ms"] = f"{elapsed:.1f}"
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if settings.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    log.info("%s %s %s %.1fms id=%s", request.method, request.url.path,
             response.status_code, elapsed, request_id)
    return response


for r in (auth.router, auth.account, prediction.router, lifestyle.router, history.router,
          alerts.router, dashboard.router, admin.router):
    app.include_router(r)


@app.get("/health", tags=["System"])
def health():
    """Liveness probe for the load balancer (SDD §11.2)."""
    return {"status": "ok"}


@app.get("/api/health", tags=["System"])
def readiness():
    """Readiness: database, cache and model status."""
    checks = {"database": False, "cache": cache.healthy(), "model": None}
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = True
        active = model_registry.active(db)
        checks["model"] = active.version if active else "rule-fallback"
    except Exception as exc:
        log.error("readiness check failed: %s", exc)
    finally:
        db.close()
    ok = checks["database"]
    return JSONResponse(status_code=200 if ok else 503,
                        content={"status": "ok" if ok else "degraded", **checks})


@app.get("/api/model-info", tags=["System"])
def model_info():
    """Public summary of the active model (shown on the patient dashboard)."""
    db = SessionLocal()
    try:
        active = model_registry.active(db)
    finally:
        db.close()
    if active is None:
        return {"available": False, "note": "No trained model is active; the rule-based "
                                            "fallback engine is serving predictions."}
    m = json.loads(active.metrics_json)
    return {"available": True, "algorithm": active.algorithm, "accuracy": active.accuracy,
            "macro_f1": active.macro_f1, "dataset": m.get("dataset"),
            "usable_records": m.get("usable_records"), "label_method": m.get("label_method"),
            "version": active.version, "feature_importances": m.get("feature_importances", {}),
            "limitation": m.get("limitation")}
