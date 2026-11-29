"""Insert-only audit writer. Owner: Phidel (table owned by Solomon).

Every create, update, confirm, call, escalate and transfer must call write_audit().
Never update or delete audit rows (the DB triggers and the ORM event in models.py
both enforce this).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .models import AuditLog


def write_audit(
    db: Session,
    *,
    staff_id: int | None,
    action: str,
    entity: str,
    entity_id: str | int,
    details: dict[str, Any] | None = None,
) -> None:
    """Append one audit row (who, what, which entity, and optional before/after).

    ``staff_id`` is None for system actions (webhook, parser). ``details`` typically
    holds ``{"before": {...}, "after": {...}}``. The row's timestamp defaults to
    ``utcnow`` in the model. Flushes so the insert is visible in the same transaction;
    the caller's session commits.
    """
    db.add(
        AuditLog(
            staff_id=staff_id,
            action=action,
            entity=entity,
            entity_id=str(entity_id),
            details=details,
        )
    )
    db.flush()
