"""Insert-only audit writer. Owner: Phidel (table owned by Solomon).

Every create, update, confirm, call, escalate and transfer must call write_audit().
Never update or delete audit rows.
"""
from sqlalchemy.orm import Session


def write_audit(db: Session, *, staff_id: int | None, action: str, entity: str,
                entity_id: str | int, details: dict | None = None) -> None:
    """TODO(phidel): insert an AuditLog row (who, what, before/after in details)."""
    raise NotImplementedError
