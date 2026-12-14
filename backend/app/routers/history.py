"""
History -> FR-HT-04, FR-PH-08, UC-03.
GET    /api/history                 summary, trend, insights, chart data, records
GET    /api/history/{id}            one full report
GET    /api/history/{id}/report.pdf downloadable PDF report (ReportGenerator)
DELETE /api/history/{id}            remove a mistaken entry
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import HealthRecord, User
from ..services import audit, report_generator
from ..services.history_manager import build_history, serialize_record

router = APIRouter(prefix="/api/history", tags=["History"])


def _owned(db: Session, user: User, record_id: str) -> HealthRecord:
    record = db.get(HealthRecord, record_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(404, "Record not found.")
    return record


@router.get("")
def history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return build_history(db, user)
    except Exception as exc:  # FR-PH-08: handle retrieval errors gracefully
        raise HTTPException(503, "Could not load your history right now. Please retry.") from exc


@router.get("/{record_id}")
def report(record_id: str, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    return serialize_record(_owned(db, user, record_id))


@router.get("/{record_id}/report.pdf")
def report_pdf(record_id: str, request: Request, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    record = _owned(db, user, record_id)
    pdf = report_generator.build_pdf(
        {"name": user.name, "email": user.email, "gender": user.gender},
        serialize_record(record))
    audit.record(db, "report_download", user.id, request, f"record={record_id}")
    filename = f"ir-report-{record.created_at:%Y%m%d}-{record_id[:8]}.pdf"
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.delete("/{record_id}", status_code=204)
def delete_record(record_id: str, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    db.delete(_owned(db, user, record_id))
    db.commit()
    audit.record(db, "record_deleted", user.id, request, f"record={record_id}")
