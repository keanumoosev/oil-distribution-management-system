from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import AuditLog, User, UserRole
from app.schemas.schemas import AuditLogPage

router = APIRouter()


@router.get("", response_model=AuditLogPage)
def list_audit_log(
    search: Optional[str] = Query(None, max_length=100),
    entity_type: Optional[str] = Query(None, max_length=30),
    action: Optional[str] = Query(None, max_length=40),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN])),
):
    """Admin only: the audit log, newest first. date_to is inclusive (the whole day)."""
    query = db.query(AuditLog)
    if search:
        like = f"%{search}%"
        query = query.filter(or_(
            AuditLog.summary.ilike(like), AuditLog.actor_email.ilike(like),
            AuditLog.entity_id.ilike(like), AuditLog.path.ilike(like),
        ))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if action:
        query = query.filter(AuditLog.action == action)
    if date_from:
        query = query.filter(AuditLog.created_at >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        query = query.filter(AuditLog.created_at < datetime.combine(date_to + timedelta(days=1), time.min, timezone.utc))

    total = query.count()
    items = query.order_by(AuditLog.created_at.desc(), AuditLog.id).offset(skip).limit(limit).all()
    return {"total": total, "items": items}
