"""
Demo data seeder: a patient with six months of history (trend chart, lifestyle
report, recommendations and a smart alert) plus an administrator account.

    python seed_demo.py

Demo patient : demo@insulin.app  / Demo@1234
Demo admin   : admin@insulin.app / Admin@1234
Re-running is safe: the demo patient is deleted and recreated.
For development and demos only; never run against production data.
"""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.cli import create_admin
from app.config import settings
from app.database import SessionLocal
from app.main import bootstrap
from app.models import HealthRecord, LifestyleData, Recommendation, User
from app.security import hash_password
from app.services import (alert_system, lifestyle_analyzer, prediction_engine,
                          recommendation_service)

DEMO_EMAIL, DEMO_PASSWORD = "demo@insulin.app", "Demo@1234"
ADMIN_EMAIL, ADMIN_PASSWORD = "admin@insulin.app", "Admin@1234"

# days_ago, age, weight, height, glucose, family, (diet, activity, sleep)
TIMELINE = [
    (180, 34, 68, 165, 92, True, ("mixed", "average", 7.0)),
    (150, 34, 71, 165, 98, True, ("mixed", "low", 6.5)),
    (120, 34, 74, 165, 104, True, ("junk", "low", 6.0)),
    (90, 34, 77, 165, 112, True, ("junk", "low", 5.5)),
    (60, 34, 80, 165, 131, True, ("junk", "low", 5.0)),
    (30, 34, 78, 165, 121, True, ("mixed", "average", 6.5)),
]


def make_record(db, user, days_ago, age, weight, height, glucose, family, habits):
    bmi = weight / ((height / 100) ** 2)
    result = prediction_engine.predict(db, age, bmi, glucose, family)
    when = datetime.now(timezone.utc) - timedelta(days=days_ago)
    rec = HealthRecord(user_id=user.id, age=age, weight_kg=weight, height_cm=height, bmi=bmi,
                       glucose=glucose, family_history=family,
                       risk_level=result["risk_level"], risk_score=result["risk_score"],
                       probabilities_json=prediction_engine.probabilities_json(result),
                       explanation=result["explanation"], model_version=result["model_version"],
                       used_fallback=result["used_fallback"], created_at=when)
    db.add(rec)
    db.flush()
    diet, activity, sleep = habits
    report = lifestyle_analyzer.analyze(diet, activity, sleep, rec.risk_level)
    db.add(LifestyleData(record_id=rec.id, diet_type=diet, activity_level=activity,
                         sleep_hours=sleep, lifestyle_score=report["lifestyle_score"],
                         report_json=json.dumps(report), created_at=when))
    for tip in recommendation_service.generate(rec.risk_level, glucose, report):
        db.add(Recommendation(record_id=rec.id, created_at=when, **tip))
    db.commit()
    alert_system.evaluate(db, rec)
    return rec


def main() -> None:
    if settings.ENV == "production":
        raise SystemExit("Refusing to seed demo data in production.")
    bootstrap()
    db = SessionLocal()
    try:
        old = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if old is not None:
            db.delete(old)
            db.commit()
        user = User(name="Demo Patient", email=DEMO_EMAIL,
                    password_hash=hash_password(DEMO_PASSWORD), age=34, gender="female",
                    contact_number="+92 300 0000000")
        db.add(user)
        db.commit()
        for row in TIMELINE:
            rec = make_record(db, user, *row)
            print(f"  {row[0]:>3} days ago -> {rec.risk_level:<6} ({rec.risk_score * 100:.0f}/100)")
    finally:
        db.close()
    create_admin(ADMIN_EMAIL, "Health Administrator", ADMIN_PASSWORD)
    print(f"\nDemo patient: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    print(f"Demo admin  : {ADMIN_EMAIL} / {ADMIN_PASSWORD}")


if __name__ == "__main__":
    main()
