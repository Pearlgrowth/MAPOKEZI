"""Audit log reader (admin only). Read-only: audit rows are never edited or deleted."""
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_session
from ..models import AuditLog, Staff
from ..schemas import AuditOut

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=list[AuditOut])
def audit_log(
    entity: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("admin")),
) -> list[AuditOut]:
    stmt = select(AuditLog, Staff.name).outerjoin(Staff, AuditLog.staff_id == Staff.id)
    if entity is not None:
        stmt = stmt.where(AuditLog.entity == entity)
    if from_ is not None:
        stmt = stmt.where(AuditLog.at >= (from_ if from_.tzinfo else from_.replace(tzinfo=UTC)))
    stmt = stmt.order_by(AuditLog.at.desc(), AuditLog.id.desc()).limit(limit)
    return [
        AuditOut(
            id=row.id,
            staff=name,
            action=row.action,
            entity=row.entity,
            entity_id=row.entity_id or "",
            details=row.details,
            at=row.at,
        )
        for row, name in db.execute(stmt).all()
    ]
