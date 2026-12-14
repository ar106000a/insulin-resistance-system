"""
Lifestyle -> FR-LA-02 (Analysis), FR-RS-03 (Recommendations), UC-02.
Attaches lifestyle data to an assessment, builds the Lifestyle Impact Report
and regenerates personalised, prioritised recommendations. Missing answers
fall back to the SRS defaults (Mixed diet / Average activity / 7 h sleep).
"""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import HealthRecord, LifestyleData, Recommendation, User
from ..schemas import LifestyleIn
from ..services import audit, lifestyle_analyzer, recommendation_service
from ..services.history_manager import serialize_record

router = APIRouter(prefix="/api/lifestyle", tags=["Lifestyle Analysis"])


@router.post("", status_code=201)
def analyze_lifestyle(payload: LifestyleIn, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    if payload.record_id:
        record = db.get(HealthRecord, payload.record_id)
        if record is None or record.user_id != user.id:
            raise HTTPException(404, "Health record not found.")
    else:
        record = db.scalar(select(HealthRecord).where(HealthRecord.user_id == user.id)
                           .order_by(HealthRecord.created_at.desc()).limit(1))
        if record is None:
            raise HTTPException(400, "Do a risk assessment first, then add lifestyle data.")

    defaults_applied = any(f not in payload.model_fields_set
                           for f in ("diet_type", "activity_level", "sleep_hours"))
    report = lifestyle_analyzer.analyze(payload.diet_type, payload.activity_level,
                                        payload.sleep_hours, record.risk_level,
                                        defaults_applied)

    for old in list(record.lifestyle) + list(record.recommendations):
        db.delete(old)
    db.flush()
    db.add(LifestyleData(record_id=record.id, diet_type=payload.diet_type,
                         activity_level=payload.activity_level,
                         sleep_hours=payload.sleep_hours,
                         lifestyle_score=report["lifestyle_score"],
                         report_json=json.dumps(report)))
    for tip in recommendation_service.generate(record.risk_level, record.glucose, report):
        db.add(Recommendation(record_id=record.id, **tip))
    db.commit()
    db.refresh(record)
    audit.record(db, "lifestyle", user.id, request, f"record={record.id}")
    return {"record": serialize_record(record)}
