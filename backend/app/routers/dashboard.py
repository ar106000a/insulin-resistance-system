"""Dashboard: one call with everything for the home screen."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Alert, User
from ..services.history_manager import build_history, serialize_alert

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    history = build_history(db, user)
    unread = list(db.scalars(select(Alert)
                             .where(Alert.user_id == user.id, Alert.is_read.is_(False))
                             .order_by(Alert.triggered_at.desc()).limit(3)))
    latest = history["records"][0] if history["records"] else None
    return {
        "user_name": user.name,
        "summary": history["summary"],
        "insights": history["insights"],
        "latest_record": latest,
        "chart_data": history["chart_data"][-10:],
        "unread_alerts": [serialize_alert(a) for a in unread],
        "top_recommendations": latest["recommendations"][:3] if latest else [],
    }
