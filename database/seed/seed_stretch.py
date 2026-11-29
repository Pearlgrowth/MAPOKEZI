"""Stretch demo data (Modules C/D/E). Run AFTER generate_fixtures.py. Fictional only.

Adds: lab tests for a seeded patient (result status), one demo camp (camp tracker),
and two facilities with Ed25519/X25519 key pairs (hospital transfer). Idempotent.

    python database/seed/seed_stretch.py
"""
from __future__ import annotations

import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, so `backend` imports

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from backend.app import keystore  # noqa: E402
from backend.app import models as m
from backend.app.db import database_url, make_engine


def main() -> None:
    engine = make_engine(database_url())
    with Session(engine) as s:
        now = datetime.now(UTC)

        # --- Module C: catalog + lab tests for seeded patients (overdue / missing / ok) ---
        if s.get(m.TestCatalog, "HBA1C") is None:
            s.add_all([
                m.TestCatalog(code="HBA1C", name="HbA1c", ready_within_hours=24),
                m.TestCatalog(code="FBC", name="Full blood count", ready_within_hours=4),
                m.TestCatalog(code="UECS", name="Urea, electrolytes, creatinine", ready_within_hours=6),
            ])
            s.flush()
        if s.scalars(select(m.LabTest)).first() is None:
            overdue = m.LabTest(patient_id=1, test_code="HBA1C", ordered_at=now - timedelta(hours=30),
                                current_stage=m.LabStage.PROCESSING)
            missing = m.LabTest(patient_id=1, test_code="FBC", ordered_at=now - timedelta(hours=6),
                                current_stage=m.LabStage.SAMPLE_COLLECTED)
            ok = m.LabTest(patient_id=2, test_code="UECS", ordered_at=now - timedelta(hours=1),
                           current_stage=m.LabStage.ORDERED)
            s.add_all([overdue, missing, ok])
            s.flush()
            s.add(m.TestEvent(lab_test_id=missing.id, stage=m.LabStage.SAMPLE_COLLECTED, at=now - timedelta(hours=5)))

        # --- Module D: one demo camp (referrals are imported from a CSV in the UI) ---
        if s.get(m.Camp, 1) is None:
            s.add(m.Camp(id=1, name="Nairobi Diabetes Camp", held_on=date(2026, 11, 20), location="Eastleigh"))

        # --- Module E: self + partner facilities with key pairs (private keys in the keystore) ---
        if s.scalars(select(m.Facility)).first() is None:
            self_keys = keystore.ensure_keys("GN-SELF")
            partner_keys = keystore.ensure_keys("PARTNER")
            s.add(m.Facility(registry_code="GN-SELF", name="Guru Nanak Ramgarhia Sikh Hospital", is_self=True,
                             sign_public_key=self_keys["sign_pk"], box_public_key=self_keys["box_pk"]))
            s.add(m.Facility(registry_code="PARTNER", name="Partner Hospital (demo)", is_self=False,
                             sign_public_key=partner_keys["sign_pk"], box_public_key=partner_keys["box_pk"]))

        # --- A confirmed booking so the "Booked" check-in tab works out of the box.
        # Wanjiru (patient 1, +254712345678) also has lab tests above, so one patient demos
        # the whole arc: booking -> check-in -> queue -> results. Her drafted inbox request
        # (slot 10) is left untouched for the inbox demo. ---
        diab = s.scalars(select(m.Clinic).where(m.Clinic.code == "DIAB")).first()
        already = s.scalars(select(m.BookingRequest).where(m.BookingRequest.status == m.RequestStatus.CONFIRMED)).first()
        if diab is not None and already is None:
            free = s.scalars(
                select(m.Slot).where(m.Slot.clinic_id == diab.id, m.Slot.is_booked.is_(False), m.Slot.id != 10)
                .order_by(m.Slot.start_at)
            ).first()
            if free is not None:
                created = datetime.combine(date(2026, 11, 29), time(8, 0), tzinfo=UTC)
                parsed = {
                    "patient_name": "Wanjiru Njeri", "phone": "+254712345678", "language": "sw",
                    "service": "DIAB", "preferred_date": None, "preferred_time_window": "morning",
                    "is_returning_patient": True, "reason_summary": "Diabetes clinic follow-up",
                    "urgency_hint": "none", "field_confidence": {}, "missing_fields": [],
                }
                s.add(m.BookingRequest(
                    patient_id=1, channel=m.Channel.PHONE, from_phone="+254712345678", parsed_json=parsed,
                    confidence=0.95, status=m.RequestStatus.CONFIRMED, slot_id=free.id,
                    created_at=created, updated_at=created, confirmed_at=created + timedelta(minutes=20),
                ))

        s.commit()
    engine.dispose()
    print("stretch demo data seeded: lab tests, camp #1, facilities, a confirmed booking")


if __name__ == "__main__":
    main()
