from datetime import datetime

from fastapi import APIRouter, Query

from ..schemas import AuditOut

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=list[AuditOut])
def audit_log(entity: str | None = None, from_: datetime | None = Query(None, alias="from")):
    # TODO(phidel): read AuditLog (admin only). Read-only endpoint; no edits ever.
    return []
