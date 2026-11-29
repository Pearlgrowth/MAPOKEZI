"""Tests for the MITRE Synthea synthetic health-record importer."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import init_db
from backend.app import models as m
from backend.app.db import make_engine
from database.seed.generate_fixtures import seed_database
from database.seed.import_synthea import SYNTHEA_PHONE_PREFIX, import_synthea


def test_import_synthea_populates_records_and_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "synthea.db"
    db_url = f"sqlite:///{db_path}"
    init_db.create_database(db_path, sla_yaml=tmp_path / "missing.yaml")
    seed_database(db_url, seed=42, reset=False)

    first = import_synthea(db_url)
    assert not first["skipped"]
    assert first["patients"] == 30
    assert first["confirmed_bookings"] == 4
    assert first["inbox_requests"] == 2
    assert first["lab_tests"] == 4
    assert first["camp_referrals"] >= 5

    # Second run must be a no-op (idempotent).
    second = import_synthea(db_url)
    assert second["skipped"] is True

    engine = make_engine(db_url)
    with Session(engine) as s:
        synthea_patients = s.scalars(
            select(m.Patient).where(m.Patient.phone.like(f"{SYNTHEA_PHONE_PREFIX}00%"))
        ).all()
        assert len(synthea_patients) == 30
        assert all(p.dob is not None for p in synthea_patients)
        # No Synthea numeric suffixes left in display names.
        assert all(not any(ch.isdigit() for ch in p.full_name) for p in synthea_patients)
        # Audit entry written.
        audits = s.scalars(
            select(m.AuditLog).where(m.AuditLog.entity == "synthea_sample_data")
        ).all()
        assert len(audits) == 1 and audits[0].action == "import"
    engine.dispose()
