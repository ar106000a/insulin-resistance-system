"""
Risk Prediction -> FR-RP-01, UC-01.
POST /api/predict: validate -> BMI -> PredictionEngine -> save HealthRecord
-> general recommendations -> AlertSystem -> respond.
"""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import HealthRecord, Recommendation, User
from ..schemas import PredictIn
from ..services import alert_system, audit, prediction_engine, recommendation_service
from ..services.history_manager import serialize_alert, serialize_record

router = APIRouter(prefix="/api/predict", tags=["Risk Prediction"])


@router.post("", status_code=201)
def predict(payload: PredictIn, request: Request, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    started = time.perf_counter()
    bmi = payload.weight_kg / ((payload.height_cm / 100.0) ** 2)
    if not 10 <= bmi <= 80:
        raise HTTPException(422, f"Computed BMI {bmi:.1f} is not medically plausible. "
                                 "Please check your weight and height.")
    try:
        result = prediction_engine.predict(db, payload.age, bmi, payload.glucose,
                                           payload.family_history)
    except Exception as exc:  # both model and fallback failed (UC-01 alt flow)
        raise HTTPException(503, "The risk engine is temporarily unavailable. "
                                 "Please retry in a moment.") from exc

    record = HealthRecord(
        user_id=user.id, age=payload.age, weight_kg=payload.weight_kg,
        height_cm=payload.height_cm, bmi=bmi, glucose=payload.glucose,
        family_history=payload.family_history, risk_level=result["risk_level"],
        risk_score=result["risk_score"],
        probabilities_json=prediction_engine.probabilities_json(result),
        explanation=result["explanation"], model_version=result["model_version"],
        used_fallback=result["used_fallback"])
    db.add(record)
    db.flush()
    for tip in recommendation_service.generate(result["risk_level"], payload.glucose, None):
        db.add(Recommendation(record_id=record.id, **tip))
    db.commit()
    db.refresh(record)

    alert = alert_system.evaluate(db, record)
    audit.record(db, "predict", user.id, request,
                 f"record={record.id} level={record.risk_level}")
    return {
        "record": serialize_record(record),
        "disclaimer": result["disclaimer"],
        "alert": serialize_alert(alert) if alert else None,
        "processing_ms": round((time.perf_counter() - started) * 1000, 1),
    }


@router.get("/latest")
def latest(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.scalar(select(HealthRecord).where(HealthRecord.user_id == user.id)
                       .order_by(HealthRecord.created_at.desc()).limit(1))
    if record is None:
        raise HTTPException(404, "No assessment yet. Do your first risk assessment.")
    return serialize_record(record)
