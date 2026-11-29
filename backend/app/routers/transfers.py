"""Hospital-to-hospital transfer (Module E, STRETCH). README 11.

Consented, signed (Ed25519) and encrypted (X25519 sealed box) front-desk record.
Nothing is created automatically on the receiving side: staff match/confirm, then import.
A package carries a unique id and expiry; the receiver rejects expired, reused, tampered
or unknown-sender packages.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import keystore
from ..audit import write_audit
from ..auth import require_role
from ..db import get_session
from ..models import (
    BookingRequest,
    Facility,
    LabStage,
    LabTest,
    Patient,
    RequestStatus,
    Slot,
    Transfer,
    TransferDirection,
    TransferStatus,
)
from ..schemas import TransferCreateIn, TransferImportIn, TransferInboundOut, TransferOut
from ..services import transfer
from ..services.transfer import TransferVerifyError

router = APIRouter(prefix="/transfers", tags=["transfers"])

TRANSFER_TTL_DAYS = 7


class InboundPackage(BaseModel):
    package: str


class PackageOut(BaseModel):
    id: str
    package: str


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _self_facility(db: Session) -> Facility:
    fac = db.scalars(select(Facility).where(Facility.is_self.is_(True))).first()
    if fac is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "this hospital's facility/keys are not configured")
    return fac


def _self_keys(db: Session) -> tuple[Facility, dict[str, str]]:
    """Self facility + its keys, keeping the DB public keys in sync with the keystore
    so another hospital verifies our outbound packages against the right signing key."""
    fac = _self_facility(db)
    keys = keystore.ensure_keys(fac.registry_code)
    if fac.sign_public_key != keys["sign_pk"] or fac.box_public_key != keys["box_pk"]:
        fac.sign_public_key, fac.box_public_key = keys["sign_pk"], keys["box_pk"]
    return fac, keys


def _out(t: Transfer, facility_name: str) -> TransferOut:
    return TransferOut(
        id=t.id, direction=str(t.direction), facility=facility_name,  # type: ignore[arg-type]
        patient_id=t.patient_id, status=str(t.status),  # type: ignore[arg-type]
        created_at=_aware(t.created_at), expires_at=_aware(t.expires_at),
    )


@router.post("", response_model=TransferOut, status_code=201)
def create_transfer(
    body: TransferCreateIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> TransferOut:
    """Record consent, build the minimum-necessary bundle, sign + encrypt to the facility."""
    facility = db.scalars(select(Facility).where(Facility.registry_code == body.facility_registry_code)).first()
    if facility is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "facility not found")
    patient = db.get(Patient, body.patient_id)
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient not found")
    self_fac, self_keys = _self_keys(db)

    now = datetime.now(UTC)
    appointments = [
        _aware(slot.start_at).isoformat()
        for slot in db.scalars(
            select(Slot)
            .join(BookingRequest, BookingRequest.slot_id == Slot.id)
            .where(BookingRequest.patient_id == patient.id,
                   BookingRequest.status.in_((RequestStatus.CONFIRMED, RequestStatus.CHECKED_IN)))
        )
        if _aware(slot.start_at) >= now
    ]
    pending = [
        {"code": lt.test_code, "stage": str(lt.current_stage)}
        for lt in db.scalars(select(LabTest).where(LabTest.patient_id == patient.id))
        if lt.current_stage != LabStage.READY
    ]
    bundle = transfer.build_bundle(
        {"full_name": patient.full_name, "phone": patient.phone}, appointments, body.reason, pending
    )
    tid = str(uuid4())
    expires = now + timedelta(days=TRANSFER_TTL_DAYS)
    payload = {"id": tid, "sender": self_fac.registry_code, "expires_at": expires.isoformat(), "bundle": bundle}
    keystore.save_package(tid, transfer.seal(payload, self_keys["sign_sk"], facility.box_public_key))

    t = Transfer(
        id=tid, direction=TransferDirection.OUTBOUND, facility_id=facility.id, patient_id=patient.id,
        consent_by=body.consent_by, consent_at=now, status=TransferStatus.CREATED, expires_at=expires,
    )
    db.add(t)
    db.flush()
    write_audit(db, staff_id=staff["id"], action="transfer", entity="transfer", entity_id=tid,
                details={"facility": facility.registry_code, "consent_by": body.consent_by})
    return _out(t, facility.name)


@router.get("/{transfer_id}/file", response_model=PackageOut)
def download(
    transfer_id: str,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> PackageOut:
    t = db.get(Transfer, transfer_id)
    if t is None or t.direction != TransferDirection.OUTBOUND:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "outbound transfer not found")
    package = keystore.load_package(transfer_id)
    if package is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "package not found")
    if t.status == TransferStatus.CREATED:
        t.status = TransferStatus.SENT
    write_audit(db, staff_id=staff["id"], action="transfer", entity="transfer", entity_id=t.id,
                details={"downloaded": True})
    return PackageOut(id=t.id, package=package)


@router.post("/inbound", response_model=TransferInboundOut)
def inbound(
    body: InboundPackage,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> TransferInboundOut:
    """Decrypt, verify sender signature, enforce expiry + one-time use."""
    _self_fac, _ = _self_keys(db)  # ensures self keys exist + DB public keys are in sync
    # Try each private box key this instance holds (production: just self; demo: self + the
    # fictional partner, so a package addressed to the partner is received on one machine).
    envelope = None
    for keys in keystore.all_keys().values():
        try:
            envelope = transfer.open_package(body.package, keys["box_sk"])
            break
        except TransferVerifyError:
            continue
    try:
        if envelope is None:
            raise TransferVerifyError("no key could decrypt this package")
        payload = envelope["payload"]
        sender_code, tid, expires_at = payload["sender"], payload["id"], payload["expires_at"]
    except (TransferVerifyError, KeyError, TypeError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"malformed package: {exc}") from None

    # One-time use: block a package that was already received/imported/rejected here. An existing
    # OUTBOUND row with this id is this same machine's own send (the single-instance demo loopback) —
    # that is allowed, and the row is reused as the received record.
    existing = db.get(Transfer, tid)
    if existing is not None and existing.status in (
        TransferStatus.RECEIVED, TransferStatus.IMPORTED, TransferStatus.REJECTED
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "package already received")
    if _aware(datetime.fromisoformat(expires_at)) < datetime.now(UTC):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "package expired")
    sender = db.scalars(select(Facility).where(Facility.registry_code == sender_code)).first()
    if sender is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unknown sender facility")
    try:
        transfer.verify(envelope, sender.sign_public_key)
    except TransferVerifyError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "signature verification failed") from None

    expiry = _aware(datetime.fromisoformat(expires_at))
    if existing is not None:  # demo loopback: reuse our own outbound row as the received record
        existing.direction = TransferDirection.INBOUND
        existing.facility_id = sender.id
        existing.status = TransferStatus.RECEIVED
        existing.patient_id = None
        t = existing
    else:
        t = Transfer(id=tid, direction=TransferDirection.INBOUND, facility_id=sender.id,
                     status=TransferStatus.RECEIVED, expires_at=expiry)
        db.add(t)
    db.flush()
    keystore.save_package(tid, body.package)  # kept so import can read the bundle
    write_audit(db, staff_id=staff["id"], action="transfer", entity="transfer", entity_id=tid,
                details={"inbound_from": sender.registry_code, "verified": True})
    return TransferInboundOut(id=tid, status="received", sender=sender.name, verified=True)


@router.post("/{transfer_id}/import", response_model=TransferOut)
def import_transfer(
    transfer_id: str,
    body: TransferImportIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> TransferOut:
    """Staff confirm the match to an existing patient, then import once."""
    t = db.get(Transfer, transfer_id)
    if t is None or t.direction != TransferDirection.INBOUND:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "inbound transfer not found")
    if t.status != TransferStatus.RECEIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, f"transfer is {t.status}, cannot import")
    if db.get(Patient, body.patient_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "patient not found")
    t.patient_id = body.patient_id
    t.status = TransferStatus.IMPORTED
    t.imported_at = datetime.now(UTC)
    db.flush()
    write_audit(db, staff_id=staff["id"], action="import", entity="transfer", entity_id=t.id,
                details={"patient_id": body.patient_id})
    return _out(t, t.facility.name)
