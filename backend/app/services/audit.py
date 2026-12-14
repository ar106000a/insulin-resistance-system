"""Audit trail writer (SDD §14.3). Never raises: auditing must not break a request."""
import logging

from fastapi import Request
from sqlalchemy.orm import Session

from ..models import AuditLog

log = logging.getLogger("app.audit")


def record(db: Session, action: str, user_id: str | None = None,
           request: Request | None = None, detail: str = "") -> None:
    try:
        ip = ua = ""
        if request is not None:
            fwd = request.headers.get("x-forwarded-for")
            ip = fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")
            ua = (request.headers.get("user-agent") or "")[:300]
        db.add(AuditLog(user_id=user_id, action=action, detail=detail[:2000],
                        ip_address=ip[:64], user_agent=ua))
        db.commit()
    except Exception as exc:  # pragma: no cover - defensive
        db.rollback()
        log.error("audit write failed: %s", exc)
