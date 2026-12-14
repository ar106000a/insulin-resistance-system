"""
Health Administrator console (SRS §2.1.1, §2.3): monitor system performance,
manage AI models and parameters, review AGGREGATED data. Patient-level
health data is never exposed here (SDD §11 Data Privacy / RBAC).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..cache import cache
from ..config import settings
from ..database import get_db
from ..deps import require_admin
from ..models import AIModel, Alert, AuditLog, HealthRecord, LifestyleData, User
from ..schemas import SettingUpdateIn, UserAdminUpdateIn
from ..services import audit, model_registry, prediction_engine, settings_store
from ..worker import retrain_model, retrain_model_sync

router = APIRouter(prefix="/api/admin", tags=["Administration"],
                   dependencies=[Depends(require_admin)])


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=30)
    count = lambda stmt: int(db.scalar(stmt) or 0)  # noqa: E731

    risk_dist = dict(db.execute(select(HealthRecord.risk_level, func.count())
                                .group_by(HealthRecord.risk_level)).all())
    diet_dist = dict(db.execute(select(LifestyleData.diet_type, func.count())
                                .group_by(LifestyleData.diet_type)).all())
    activity_dist = dict(db.execute(select(LifestyleData.activity_level, func.count())
                                    .group_by(LifestyleData.activity_level)).all())
    avg = db.execute(select(func.avg(HealthRecord.risk_score), func.avg(HealthRecord.bmi),
                            func.avg(HealthRecord.glucose))).one()

    daily = {}
    for created, level in db.execute(select(HealthRecord.created_at, HealthRecord.risk_level)
                                     .where(HealthRecord.created_at >= since)):
        day = created.strftime("%Y-%m-%d")
        bucket = daily.setdefault(day, {"date": day, "Low": 0, "Medium": 0, "High": 0})
        bucket[level] += 1

    return {
        "users": {
            "total": count(select(func.count()).select_from(User)),
            "patients": count(select(func.count()).select_from(User).where(User.role == "patient")),
            "active_30d": count(select(func.count(func.distinct(HealthRecord.user_id)))
                                .where(HealthRecord.created_at >= since)),
        },
        "assessments": {
            "total": count(select(func.count()).select_from(HealthRecord)),
            "last_30d": count(select(func.count()).select_from(HealthRecord)
                              .where(HealthRecord.created_at >= since)),
            "fallback_used": count(select(func.count()).select_from(HealthRecord)
                                   .where(HealthRecord.used_fallback.is_(True))),
            "risk_distribution": {lv: int(risk_dist.get(lv, 0)) for lv in ("Low", "Medium", "High")},
            "avg_risk_score": round(float(avg[0]), 4) if avg[0] is not None else None,
            "avg_bmi": round(float(avg[1]), 1) if avg[1] is not None else None,
            "avg_glucose": round(float(avg[2]), 1) if avg[2] is not None else None,
            "daily_30d": sorted(daily.values(), key=lambda d: d["date"]),
        },
        "lifestyle": {"diet": diet_dist, "activity": activity_dist},
        "alerts": {
            "total": count(select(func.count()).select_from(Alert)),
            "unread": count(select(func.count()).select_from(Alert).where(Alert.is_read.is_(False))),
            "critical": count(select(func.count()).select_from(Alert)
                              .where(Alert.severity == "critical")),
        },
        "system": {"cache": cache.kind,
                   "async_tasks": "celery" if settings.CELERY_BROKER_URL else "inline",
                   "database": "sqlite" if settings.is_sqlite else "postgresql"},
    }


# ---------------- AI models ----------------
@router.get("/models")
def list_models(db: Session = Depends(get_db)):
    rows = db.scalars(select(AIModel).order_by(AIModel.registered_at.desc()))
    return [model_registry.serialize(m) for m in rows]


@router.post("/models/{model_id}/activate")
def activate_model(model_id: str, request: Request, db: Session = Depends(get_db),
                   admin: User = Depends(require_admin)):
    try:
        row = model_registry.activate(db, model_id)
    except LookupError:
        raise HTTPException(404, "Model not found.") from None
    except FileNotFoundError as exc:
        raise HTTPException(409, str(exc)) from exc
    prediction_engine.reset()
    audit.record(db, "model_activated", admin.id, request, f"version={row.version}")
    return model_registry.serialize(row)


@router.post("/models/retrain", status_code=202)
def retrain(background: BackgroundTasks, request: Request, db: Session = Depends(get_db),
            admin: User = Depends(require_admin)):
    audit.record(db, "model_retrain_requested", admin.id, request)
    if settings.CELERY_BROKER_URL:
        task = retrain_model.delay()
        return {"status": "queued", "task_id": task.id}
    background.add_task(retrain_model_sync)
    return {"status": "started",
            "note": "Training runs in the background; refresh the list in a few seconds."}


# ---------------- AI / alert parameters ----------------
@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return settings_store.all_settings(db)


@router.put("/settings/{key}")
def put_setting(key: str, payload: SettingUpdateIn, request: Request,
                db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        row = settings_store.update(db, key, payload.value)
    except KeyError:
        raise HTTPException(404, "Unknown setting.") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    audit.record(db, "setting_changed", admin.id, request, f"{key}={payload.value}")
    return row


# ---------------- users (account metadata only, no health data) ----------------
@router.get("/users")
def list_users(db: Session = Depends(get_db), q: str = "", page: int = Query(1, ge=1),
               page_size: int = Query(25, ge=1, le=100)):
    stmt = select(User)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q.lower()}%"))
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    counts = dict(db.execute(select(HealthRecord.user_id, func.count())
                             .group_by(HealthRecord.user_id)).all())
    users = db.scalars(stmt.order_by(User.created_at.desc())
                       .offset((page - 1) * page_size).limit(page_size))
    return {"total": total, "page": page, "page_size": page_size, "items": [
        {"id": u.id, "email": u.email, "role": u.role, "is_active": u.is_active,
         "created_at": u.created_at.isoformat(),
         "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
         "assessments": int(counts.get(u.id, 0)),
         "locked": bool(u.locked_until and (u.locked_until.replace(tzinfo=timezone.utc)
                                            if u.locked_until.tzinfo is None else u.locked_until)
                        > datetime.now(timezone.utc))}
        for u in users]}


@router.patch("/users/{user_id}")
def update_user(user_id: str, payload: UserAdminUpdateIn, request: Request,
                db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found.")
    if user.id == admin.id:
        raise HTTPException(400, "You cannot change your own role or status.")
    changes = payload.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(user, k, v)
    if payload.is_active is True:
        user.locked_until, user.failed_attempts = None, 0
    db.commit()
    audit.record(db, "user_updated", admin.id, request, f"user={user_id} {changes}")
    return {"id": user.id, "role": user.role, "is_active": user.is_active}


@router.get("/audit-logs")
def audit_logs(db: Session = Depends(get_db), action: str = "",
               limit: int = Query(100, ge=1, le=500)):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return [{"id": a.id, "user_id": a.user_id, "action": a.action, "detail": a.detail,
             "ip_address": a.ip_address, "created_at": a.created_at.isoformat()}
            for a in db.scalars(stmt)]
