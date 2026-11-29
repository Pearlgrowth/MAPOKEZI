"""Insert-only audit writer. Owner: Phidel (table owned by Solomon).

Every create, update, confirm, call, escalate and transfer must call write_audit().
Never update or delete audit rows.
"""
from sqlalchemy.orm import Session
from .models import AuditLog


def write_audit(db: Session, *, staff_id: int | None, action: str, entity: str,
                entity_id: str | int, details: dict | None = None) -> None:
    """Insert immutable actor/action/entity/timestamp and relevant change data."""
    db.add(AuditLog(staff_id=staff_id, action=action, entity=entity,
                    entity_id=str(entity_id), details=details or {}))
