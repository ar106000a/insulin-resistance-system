"""
Async task queue (SDD §10: Alert Scheduler = Celery + Redis).

With CELERY_BROKER_URL set, run:
    celery -A app.worker worker --loglevel=INFO
    celery -A app.worker beat   --loglevel=INFO
Without a broker, tasks execute eagerly in-process so development and tests
need no extra services.
"""
import logging
import sys

from celery import Celery

from .config import PROJECT_DIR, settings
from .database import SessionLocal

log = logging.getLogger("app.worker")

celery_app = Celery("insulin_ir",
                    broker=settings.CELERY_BROKER_URL or "memory://",
                    backend=settings.REDIS_URL or None)
celery_app.conf.update(
    task_always_eager=not settings.CELERY_BROKER_URL,
    task_acks_late=True,                 # failed tasks are redelivered
    task_reject_on_worker_lost=True,
    task_default_queue="ir-default",
    timezone="UTC",
    beat_schedule={
        "alert-sweep": {"task": "ir.sweep_alerts",
                        "schedule": settings.ALERT_SWEEP_MINUTES * 60.0},
    },
)


@celery_app.task(name="ir.sweep_alerts", autoretry_for=(Exception,),
                 retry_backoff=True, max_retries=3)
def sweep_alerts() -> int:
    from .services import alert_system
    db = SessionLocal()
    try:
        created = alert_system.sweep(db)
        log.info("alert sweep created %d alert(s)", created)
        return created
    finally:
        db.close()


def retrain_model_sync() -> dict:
    """Train a new model version and register it (not activated automatically)."""
    ml_dir = str(PROJECT_DIR / "ml")
    if ml_dir not in sys.path:
        sys.path.insert(0, ml_dir)
    import train_model  # noqa: E402  (ml/train_model.py)

    from .services import model_registry
    metrics = train_model.train(artifacts=settings.MODEL_DIR, verbose=False)
    db = SessionLocal()
    try:
        model_registry.sync(db)
    finally:
        db.close()
    log.info("retrained model %s (%s, acc %.3f)", metrics["version"],
             metrics["algorithm"], metrics["selected_accuracy"])
    return {"version": metrics["version"], "algorithm": metrics["algorithm"],
            "accuracy": metrics["selected_accuracy"]}


@celery_app.task(name="ir.retrain_model")
def retrain_model() -> dict:
    return retrain_model_sync()
