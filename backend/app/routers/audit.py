from datetime import datetime

from fastapi import APIRouter, Query
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..auth import require_role
from ..db import get_session
from ..schemas import AuditOut

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=list[AuditOut])
def audit_log(entity: str | None = None, from_: datetime | None = Query(None, alias="from"),
              db: Session = Depends(get_session),
              _user: dict = Depends(require_role("admin"))):
    query = select(models.AuditLog, models.Staff.name).outerjoin(
        models.Staff, models.Staff.id == models.AuditLog.staff_id)
    if entity:
        query = query.where(models.AuditLog.entity == entity)
    if from_:
        query = query.where(models.AuditLog.at >= from_)
    rows = db.execute(query.order_by(models.AuditLog.at.desc(), models.AuditLog.id.desc()).limit(500)).all()
    return [{"id": row.id, "staff": name, "action": row.action, "entity": row.entity,
             "entity_id": row.entity_id or "", "details": row.details, "at": row.at}
            for row, name in rows]
