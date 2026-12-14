"""Smart Alerts -> FR-SA-05, UC-05 (listing and acknowledging alerts)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Alert, User
from ..services.history_manager import serialize_alert

router = APIRouter(prefix="/api/alerts", tags=["Smart Alerts"])


@router.get("")
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    alerts = list(db.scalars(select(Alert).where(Alert.user_id == user.id)
                             .order_by(Alert.triggered_at.desc())))
    return {"unread_count": sum(1 for a in alerts if not a.is_read),
            "alerts": [serialize_alert(a) for a in alerts]}


@router.get("/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    n = db.scalar(select(func.count()).select_from(Alert)
                  .where(Alert.user_id == user.id, Alert.is_read.is_(False)))
    return {"unread_count": int(n or 0)}


@router.post("/{alert_id}/read")
def mark_read(alert_id: str, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    alert = db.get(Alert, alert_id)
    if alert is None or alert.user_id != user.id:
        raise HTTPException(404, "Alert not found.")
    alert.is_read = True
    db.commit()
    return serialize_alert(alert)


@router.post("/read-all")
def mark_all_read(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.execute(update(Alert).where(Alert.user_id == user.id).values(is_read=True))
    db.commit()
    return {"ok": True}
