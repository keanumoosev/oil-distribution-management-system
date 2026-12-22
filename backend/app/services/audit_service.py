"""Audit log helpers. record() only db.add()s the row, so it commits together with the change itself."""
import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.request_log import request_context
from app.models.models import AuditLog, User


def jsonable(value: Any) -> Any:
    """Converts values to something JSONB can store."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, enum.Enum):
        return jsonable(value.value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (uuid.UUID, datetime, date)):
        return str(value) if isinstance(value, uuid.UUID) else value.isoformat()
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    return str(value)


def diff(obj: Any, changes: dict) -> dict:
    """Returns {"field": {"old": ..., "new": ...}} for the fields whose value really changes."""
    result = {}
    for field, new in changes.items():
        old = getattr(obj, field, None)
        if old != new:
            result[field] = {"old": jsonable(old), "new": jsonable(new)}
    return result


def record(
    db: Session,
    actor: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Any,
    summary: str,
    details: Optional[dict] = None,
    actor_email: Optional[str] = None,
) -> None:
    """Adds one audit row to the session (no commit). Never pass passwords, tokens or request bodies."""
    ctx = request_context.get() or {}
    email = actor_email if actor_email is not None else (actor.email if actor else None)
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=email[:255] if email else None,
        action=action[:40],
        entity_type=entity_type[:30],
        entity_id=str(entity_id)[:64] if entity_id is not None else None,
        summary=summary[:255],
        details=jsonable(details) if details is not None else None,
        method=ctx.get("method"),
        path=ctx.get("path"),
        ip=ctx.get("ip"),
    ))
