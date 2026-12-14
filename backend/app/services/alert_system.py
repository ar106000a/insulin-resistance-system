"""
AlertSystem (SDD §5) -> FR-SA-05, UC-05.

Called right after each new assessment (so the user sees the alert on screen
immediately) and again by the scheduled sweep (Celery beat), which catches
anything missed. evaluate() is idempotent: one alert per record at most.

Escalation rule:
  * needs at least one earlier record (UC-05: two records in total)
  * latest level is worse than the previous level (Low->Medium, Medium->High)
  * AND the latest score exceeds the historical average by the admin-tunable
    noise margin, so a single small fluctuation never triggers an alert
"""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Alert, HealthRecord
from . import settings_store

LEVEL_RANK = {"Low": 0, "Medium": 1, "High": 2}
SUGGESTION = "Please consult a doctor for clinical testing (fasting insulin, HbA1c or OGTT)."


def evaluate(db: Session, record: HealthRecord) -> Alert | None:
    if db.scalar(select(Alert).where(Alert.record_id == record.id)) is not None:
        return None  # already alerted for this record

    window = int(settings_store.get(db, "alert_history_window"))
    margin = settings_store.get(db, "alert_noise_margin")
    prior = list(db.scalars(
        select(HealthRecord)
        .where(HealthRecord.user_id == record.user_id,
               HealthRecord.created_at < record.created_at)
        .order_by(HealthRecord.created_at.desc())
        .limit(window)))
    if not prior:
        return None

    previous = prior[0]
    hist_avg = sum(r.risk_score for r in prior) / len(prior)
    escalated = LEVEL_RANK[record.risk_level] > LEVEL_RANK[previous.risk_level]
    if not escalated or (record.risk_score - hist_avg) < margin:
        return None

    alert = Alert(
        user_id=record.user_id, record_id=record.id,
        severity="critical" if record.risk_level == "High" else "warning",
        previous_level=previous.risk_level, current_level=record.risk_level,
        message=(f"Risk Escalation Detected: your risk moved from {previous.risk_level} to "
                 f"{record.risk_level} (score {record.risk_score * 100:.0f}/100 vs your "
                 f"historical average {hist_avg * 100:.0f}/100)."),
        suggestion=SUGGESTION,
        triggered_at=record.created_at)
    db.add(alert)
    try:
        db.commit()
    except IntegrityError:  # a concurrent sweep created it first
        db.rollback()
        return None
    db.refresh(alert)
    return alert


def sweep(db: Session) -> int:
    """Scheduled job: evaluate each user's latest record that has no alert yet."""
    latest = (select(HealthRecord.user_id, func.max(HealthRecord.created_at).label("ts"))
              .group_by(HealthRecord.user_id).subquery())
    candidates = db.scalars(
        select(HealthRecord)
        .join(latest, (HealthRecord.user_id == latest.c.user_id)
              & (HealthRecord.created_at == latest.c.ts))
        .outerjoin(Alert, Alert.record_id == HealthRecord.id)
        .where(Alert.id.is_(None)))
    return sum(1 for rec in list(candidates) if evaluate(db, rec) is not None)
