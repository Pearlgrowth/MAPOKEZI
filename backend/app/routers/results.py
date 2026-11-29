"""Result status (Module C, STRETCH). README 9. Status only — never result values.

Reception searches a patient's tests and sees the latest stage plus an overdue/missing
flag; the lab records stage changes; reception escalates; the lab works its list.
"""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import require_role
from ..config import load_rules
from ..db import get_session
from ..models import (
    Escalation,
    EscalationStatus,
    LabStage,
    LabTest,
    Patient,
    TestCatalog,
    TestEvent,
)
from ..phone import try_normalise_phone
from ..schemas import EscalateIn, EscalationOut, StageEntry, StageEventIn, TestStatusOut
from ..services import tat

router = APIRouter(tags=["results"])


def _rules() -> dict:
    try:
        return load_rules("turnaround")
    except FileNotFoundError:
        return {}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _status_out(db: Session, test: LabTest) -> TestStatusOut:
    events = sorted(test.events, key=lambda e: e.at)
    sample_at = next((e.at for e in events if e.stage == LabStage.SAMPLE_COLLECTED), None)
    catalog = db.get(TestCatalog, test.test_code)
    patient = db.get(Patient, test.patient_id)
    flag = tat.compute_flag(
        current_stage=str(test.current_stage),
        ordered_at=_aware(test.ordered_at),
        sample_collected_at=_aware(sample_at) if sample_at else None,
        now=datetime.now(UTC),
        test_code=test.test_code,
        rules=_rules(),
    )
    return TestStatusOut(
        lab_test_id=test.id,
        patient_id=test.patient_id,
        patient_name=patient.full_name if patient else "",
        test_code=test.test_code,
        test_name=catalog.name if catalog else test.test_code,
        current_stage=str(test.current_stage),  # type: ignore[arg-type]
        flag=flag,  # type: ignore[arg-type]
        ordered_at=_aware(test.ordered_at),
        stages=[StageEntry(stage=str(e.stage), at=_aware(e.at)) for e in events],  # type: ignore[arg-type]
    )


@router.get("/results/search", response_model=list[TestStatusOut])
def search(
    q: str = Query(min_length=1),
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "lab", "admin")),
) -> list[TestStatusOut]:
    """Find a patient's tests by name or phone, with the latest stage and flag."""
    phone = try_normalise_phone(q)
    name_like = Patient.full_name.ilike(f"%{q}%")
    # don't let phone=None collapse to `phone IS NULL` (which would match everyone)
    clause = name_like if phone is None else or_(name_like, Patient.phone == phone)
    patient_ids = db.scalars(select(Patient.id).where(clause)).all()
    if not patient_ids:
        return []
    tests = db.scalars(
        select(LabTest).where(LabTest.patient_id.in_(patient_ids)).order_by(LabTest.ordered_at.desc())
    ).all()
    return [_status_out(db, t) for t in tests]


@router.post("/tests/{test_id}/events", response_model=TestStatusOut)
def record_stage(
    test_id: int,
    body: StageEventIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("lab", "admin")),
) -> TestStatusOut:
    """Lab records a stage change."""
    test = db.get(LabTest, test_id)
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lab test not found")
    at = _aware(body.at) if body.at else datetime.now(UTC)
    db.add(TestEvent(lab_test_id=test.id, stage=LabStage(body.stage), at=at, staff_id=staff["id"]))
    test.current_stage = LabStage(body.stage)
    db.flush()
    write_audit(db, staff_id=staff["id"], action="update", entity="lab_test", entity_id=test.id,
                details={"stage": body.stage})
    db.refresh(test)
    return _status_out(db, test)


@router.post("/tests/{test_id}/escalate", response_model=EscalationOut)
def escalate(
    test_id: int,
    body: EscalateIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> EscalationOut:
    """Reception raises an overdue/missing escalation to the lab."""
    test = db.get(LabTest, test_id)
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lab test not found")
    esc = Escalation(lab_test_id=test.id, raised_by=staff["id"], reason=body.reason, note=body.note)  # type: ignore[arg-type]
    db.add(esc)
    db.flush()
    write_audit(db, staff_id=staff["id"], action="escalate", entity="lab_test", entity_id=test.id,
                details={"reason": body.reason})
    return EscalationOut(
        id=esc.id, lab_test_id=test.id, test_code=test.test_code, reason=body.reason,
        status="open", note=esc.note, raised_at=_aware(esc.raised_at),
    )


@router.get("/escalations", response_model=list[EscalationOut])
def escalations(
    status: str = Query("open"),
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("lab", "admin")),
) -> list[EscalationOut]:
    stmt = select(Escalation, LabTest.test_code).join(LabTest, Escalation.lab_test_id == LabTest.id)
    if status in ("open", "resolved"):
        stmt = stmt.where(Escalation.status == EscalationStatus(status))
    stmt = stmt.order_by(Escalation.raised_at.desc())
    return [
        EscalationOut(
            id=esc.id, lab_test_id=esc.lab_test_id, test_code=code, reason=str(esc.reason),  # type: ignore[arg-type]
            status=str(esc.status), note=esc.note, raised_at=_aware(esc.raised_at),  # type: ignore[arg-type]
        )
        for esc, code in db.execute(stmt).all()
    ]
