"""Camp tracker (Module D, STRETCH). README 10.

Import a camp list (CSV/Excel only - no photos), rank by reading band, suggest a
patient match for staff to confirm, work a call list, and show the funnel.
"""
from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import require_role
from ..config import load_rules
from ..db import get_session
from ..models import CallAttempt, CallOutcome, Camp, CampReferral, Patient, ReferralStage, RiskLevel
from ..phone import try_normalise_phone
from ..schemas import CallAttemptIn, FunnelOut, ImportSummary, ReferralOut
from ..services import matching, risk

router = APIRouter(tags=["camps"])

_RISK_RANK = {RiskLevel.HIGH: 3, RiskLevel.MEDIUM: 2, RiskLevel.LOW: 1, None: 0}


def _risk_rules() -> dict:
    try:
        return load_rules("risk")
    except FileNotFoundError:
        return {}


def _parse_upload(filename: str, data: bytes) -> list[dict[str, Any]]:
    """Parse a CSV or Excel camp list into row dicts (lower-cased headers)."""
    if filename.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook

        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True)) if ws else []
        if not rows:
            return []
        header = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
        return [dict(zip(header, r, strict=False)) for r in rows[1:]]
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip().lower(): v for k, v in row.items()} for row in reader]


def _readings(row: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    for key, value in row.items():
        if key in ("name", "phone") or value in (None, ""):
            continue
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _referral_out(r: CampReferral, suggested: int | None = None) -> ReferralOut:
    return ReferralOut(
        id=r.id, name=r.name, phone=r.phone,
        risk_level=str(r.risk_level) if r.risk_level else None,  # type: ignore[arg-type]
        stage=str(r.stage), attempts=r.attempts, readings=r.readings,  # type: ignore[arg-type]
        patient_id=r.patient_id, suggested_patient_id=suggested,
    )


@router.post("/camps/{camp_id}/import", response_model=ImportSummary)
async def import_list(
    camp_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("nurse", "admin")),
) -> ImportSummary:
    if db.get(Camp, camp_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "camp not found")
    rows = _parse_upload(file.filename or "list.csv", await file.read())
    rules = _risk_rules()
    candidates = [
        (pid, name, phone)
        for pid, name, phone in db.execute(select(Patient.id, Patient.full_name, Patient.phone)).all()
    ]
    imported = suggested = 0
    for row in rows:
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        phone = try_normalise_phone(str(row.get("phone") or "") or None)
        readings = _readings(row)
        level = risk.compute(readings, rules)
        match = matching.best_match(name, phone, candidates)
        if match is not None:
            suggested += 1
        db.add(CampReferral(
            camp_id=camp_id, name=name, phone=phone, readings=readings or None,
            risk_level=RiskLevel(level) if level else None,
        ))
        imported += 1
    db.flush()
    write_audit(db, staff_id=staff["id"], action="import", entity="camp", entity_id=camp_id,
                details={"imported": imported})
    return ImportSummary(imported=imported, suggested_matches=suggested)


@router.get("/camps/{camp_id}/referrals", response_model=list[ReferralOut])
def referrals(
    camp_id: int,
    stage: str | None = None,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("nurse", "admin")),
) -> list[ReferralOut]:
    """Ranked call list: highest reading band first, then most attempts-needed."""
    stmt = select(CampReferral).where(CampReferral.camp_id == camp_id)
    if stage is not None:
        stmt = stmt.where(CampReferral.stage == ReferralStage(stage))
    rows = list(db.scalars(stmt))
    rows.sort(key=lambda r: (-_RISK_RANK[r.risk_level], r.attempts, r.id))
    candidates = [
        (pid, name, phone)
        for pid, name, phone in db.execute(select(Patient.id, Patient.full_name, Patient.phone)).all()
    ]
    out = []
    for r in rows:
        suggested = r.patient_id or matching.best_match(r.name, r.phone, candidates)
        out.append(_referral_out(r, suggested))
    return out


@router.post("/referrals/{referral_id}/attempts", response_model=ReferralOut)
def log_attempt(
    referral_id: int,
    body: CallAttemptIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("nurse", "admin")),
) -> ReferralOut:
    ref = db.get(CampReferral, referral_id)
    if ref is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "referral not found")
    ref.attempts += 1
    stage_map = {
        "booked": ReferralStage.BOOKED,
        "declined": ReferralStage.DECLINED,
        "wrong_number": ReferralStage.LOST,
        "call_back": ReferralStage.NO_ANSWER,
    }
    if body.outcome == "no_answer":
        ref.stage = ReferralStage.SMS_REMINDER if ref.attempts >= 3 else ReferralStage.NO_ANSWER
    else:
        ref.stage = stage_map[body.outcome]
    db.add(CallAttempt(referral_id=ref.id, staff_id=staff["id"], outcome=CallOutcome(body.outcome), note=body.note))
    db.flush()
    write_audit(db, staff_id=staff["id"], action="call", entity="camp_referral", entity_id=ref.id,
                details={"outcome": body.outcome, "stage": str(ref.stage)})
    return _referral_out(ref, ref.patient_id)


@router.get("/camps/{camp_id}/funnel", response_model=FunnelOut)
def funnel(
    camp_id: int,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("nurse", "admin")),
) -> FunnelOut:
    def count(*stages: ReferralStage) -> int:
        stmt = select(func.count()).select_from(CampReferral).where(CampReferral.camp_id == camp_id)
        if stages:
            stmt = stmt.where(CampReferral.stage.in_(stages))
        return db.execute(stmt).scalar() or 0

    screened = count()
    not_called = count(ReferralStage.NOT_CALLED)
    booked = count(ReferralStage.BOOKED, ReferralStage.ATTENDED, ReferralStage.NO_SHOW)
    attended = count(ReferralStage.ATTENDED)
    return FunnelOut(screened=screened, called=screened - not_called, booked=booked, attended=attended)
