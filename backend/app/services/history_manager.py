"""
HistoryManager (SDD §5) -> FR-HT-04, FR-PH-08, UC-03.
Chronological retrieval, trend calculation (Increasing / Stable / Decreasing),
and serialisation of full reports.
"""
import json

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import Alert, HealthRecord, User
from . import settings_store


def get_records(db: Session, user: User) -> list[HealthRecord]:
    return list(db.scalars(
        select(HealthRecord)
        .where(HealthRecord.user_id == user.id)
        .options(selectinload(HealthRecord.lifestyle),
                 selectinload(HealthRecord.recommendations))
        .order_by(HealthRecord.created_at.asc())))


def compute_trend(scores: list[float], threshold: float = 0.03) -> str:
    """Least-squares slope of the last (up to) 5 risk scores -> trend label."""
    if len(scores) < 2:
        return "Not enough data"
    recent = scores[-5:]
    slope = float(np.polyfit(range(len(recent)), recent, 1)[0])
    if slope > threshold:
        return "Increasing"
    if slope < -threshold:
        return "Decreasing"
    return "Stable"


def serialize_record(record: HealthRecord) -> dict:
    try:
        extra = json.loads(record.probabilities_json)
    except (TypeError, ValueError):
        extra = {}
    lifestyle = record.lifestyle[0] if record.lifestyle else None
    data = {
        "id": record.id,
        "created_at": record.created_at.isoformat(),
        "age": record.age,
        "weight_kg": record.weight_kg,
        "height_cm": record.height_cm,
        "bmi": round(record.bmi, 1),
        "glucose": record.glucose,
        "family_history": record.family_history,
        "risk_level": record.risk_level,
        "risk_score": record.risk_score,
        "risk_percent": round(record.risk_score * 100),
        "probabilities": extra.get("probabilities", {}),
        "factors": extra.get("factors", []),
        "explanation": record.explanation,
        "model_version": record.model_version,
        "used_fallback": record.used_fallback,
        "lifestyle": None,
        "recommendations": [
            {"category": r.category, "priority": r.priority, "title": r.title,
             "detail": r.detail, "rationale": r.rationale}
            for r in sorted(record.recommendations, key=lambda x: x.priority)],
    }
    if lifestyle is not None:
        try:
            report = json.loads(lifestyle.report_json)
        except (TypeError, ValueError):
            report = {}
        data["lifestyle"] = {
            "diet_type": lifestyle.diet_type,
            "activity_level": lifestyle.activity_level,
            "sleep_hours": lifestyle.sleep_hours,
            "lifestyle_score": lifestyle.lifestyle_score,
            "report": report,
        }
    return data


def _insights(records: list[HealthRecord], trend: str) -> list[str]:
    """Summarised insights for the history dashboard (FR-PH-08)."""
    first, last = records[0], records[-1]
    out = []
    if len(records) >= 2:
        d_score = (last.risk_score - first.risk_score) * 100
        direction = "risen" if d_score > 0 else "fallen"
        if abs(d_score) >= 1:
            out.append(f"Your risk score has {direction} by {abs(d_score):.0f} points "
                       f"since your first assessment.")
        d_bmi = last.bmi - first.bmi
        if abs(d_bmi) >= 0.5:
            out.append(f"BMI changed from {first.bmi:.1f} to {last.bmi:.1f}.")
        d_glu = last.glucose - first.glucose
        if abs(d_glu) >= 5:
            out.append(f"Fasting glucose changed from {first.glucose:.0f} to "
                       f"{last.glucose:.0f} mg/dL.")
    if trend == "Increasing":
        out.append("Your recent trend is upward. Review your lifestyle recommendations "
                   "and consider seeing a doctor.")
    elif trend == "Decreasing":
        out.append("Your recent trend is improving. Keep up the changes you have made.")
    return out


def build_history(db: Session, user: User) -> dict:
    records = get_records(db, user)
    if not records:
        return {"summary": {"total_assessments": 0, "trend": "Not enough data",
                            "latest_risk": None, "latest_score": None,
                            "average_score": None},
                "insights": [], "records": [], "chart_data": [],
                "message": "No previous records found."}
    threshold = settings_store.get(db, "trend_slope_threshold")
    trend = compute_trend([r.risk_score for r in records], threshold)
    latest = records[-1]
    return {
        "summary": {
            "total_assessments": len(records),
            "trend": trend,
            "latest_risk": latest.risk_level,
            "latest_score": latest.risk_score,
            "average_score": round(float(np.mean([r.risk_score for r in records])), 4),
        },
        "insights": _insights(records, trend),
        "records": [serialize_record(r) for r in reversed(records)],  # newest first
        "chart_data": [
            {"date": r.created_at.strftime("%d %b"), "iso_date": r.created_at.isoformat(),
             "score": round(r.risk_score * 100), "level": r.risk_level,
             "bmi": round(r.bmi, 1), "glucose": r.glucose}
            for r in records],
    }


def serialize_alert(alert: Alert) -> dict:
    return {"id": alert.id, "severity": alert.severity, "message": alert.message,
            "suggestion": alert.suggestion, "previous_level": alert.previous_level,
            "current_level": alert.current_level, "is_read": alert.is_read,
            "record_id": alert.record_id, "triggered_at": alert.triggered_at.isoformat()}
