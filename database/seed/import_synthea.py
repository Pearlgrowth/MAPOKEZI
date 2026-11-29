"""Import synthetic health records from MITRE Synthea CSV data into Seva Desk.

Source: https://synthetichealth.github.io/synthea-sample-data/
Citation: Walonoski J et al., "Synthea: An approach, method, and software mechanism for
generating synthetic patients and the synthetic electronic health care record", JAMIA 2018.

Non-negotiable rules enforced:
- 100% synthetic/fictional data (MITRE Synthea).
- NEVER imports or stores clinical observation / lab result values — only test status
  tracking (ordered -> sample_collected -> received_in_lab -> processing -> verified -> ready).
- Kenyan E.164 synthetic phone numbers (+254799XXXXXX) so records never collide with
  core fixtures (+254712... / +254700...).
- Works completely offline using the bundled subset in database/seed/data/synthea/,
  and also supports --zip <path> or --download for any full Synthea CSV export.
- Idempotent: re-running skips already-imported Synthea records.

Usage:
    python database/seed/import_synthea.py
    python database/seed/import_synthea.py --dir path/to/synthea_csv
    python database/seed/import_synthea.py --zip path/to/synthea_sample_data_csv_latest.zip
    python database/seed/import_synthea.py --download
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import re
import sys
import urllib.request
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from backend.app import models as m  # noqa: E402
from backend.app.db import database_url, make_engine  # noqa: E402

SYNTHEA_ZIP_URL = (
    "https://synthetichealth.github.io/synthea-sample-data/"
    "downloads/latest/synthea_sample_data_csv_latest.zip"
)
DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data" / "synthea"
SYNTHEA_PHONE_PREFIX = "+254799"


def _clean_name(first: str, last: str) -> str:
    """Strip Synthea's synthetic numeric suffixes (e.g. 'Sharyl439' -> 'Sharyl')."""
    f = re.sub(r"\d+$", "", first or "").strip()
    l = re.sub(r"\d+$", "", last or "").strip()
    return f"{f} {l}".strip() or "Synthetic Patient"


def _synthetic_phone(index: int) -> str:
    """Deterministic fictional Kenyan E.164 phone in +254799000001..+254799999999."""
    return f"{SYNTHEA_PHONE_PREFIX}{index:06d}"


def _parse_dob(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        d = date.fromisoformat(raw[:10])
    except ValueError:
        return None
    return d if d <= date.today() else None


def _clinic_for_conditions(descriptions: list[str]) -> str:
    blob = " | ".join(d.lower() for d in descriptions)
    if "pregnan" in blob or "prenatal" in blob or "gestation" in blob:
        return "ANC"
    if "diabetes" in blob or "prediabetes" in blob:
        return "DIAB"
    if "hypertension" in blob:
        return "HTN"
    return "GOPD"


def _load_csv_rows(source: Path | zipfile.ZipFile, filename: str) -> list[dict[str, str]]:
    if isinstance(source, zipfile.ZipFile):
        if filename not in source.namelist():
            return []
        with source.open(filename) as fh:
            return list(csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")))
    path = source / filename
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _load_synthea_tables(
    *, data_dir: Path | None = None, zip_path: Path | None = None, download: bool = False
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    if download:
        with urllib.request.urlopen(SYNTHEA_ZIP_URL, timeout=60) as resp:
            buf = io.BytesIO(resp.read())
        with zipfile.ZipFile(buf) as zf:
            return (
                _load_csv_rows(zf, "patients.csv"),
                _load_csv_rows(zf, "conditions.csv"),
                _load_csv_rows(zf, "encounters.csv"),
            )
    if zip_path is not None:
        with zipfile.ZipFile(zip_path) as zf:
            return (
                _load_csv_rows(zf, "patients.csv"),
                _load_csv_rows(zf, "conditions.csv"),
                _load_csv_rows(zf, "encounters.csv"),
            )
    src = data_dir or DEFAULT_DATA_DIR
    return (
        _load_csv_rows(src, "patients.csv"),
        _load_csv_rows(src, "conditions.csv"),
        _load_csv_rows(src, "encounters.csv"),
    )


def import_synthea(
    db_url: str | None = None,
    *,
    data_dir: Path | None = None,
    zip_path: Path | None = None,
    download: bool = False,
    limit: int = 30,
) -> dict[str, Any]:
    """Import Synthea synthetic patients, clinic bookings, lab-test statuses, and camp referrals."""
    raw_patients, raw_conditions, raw_encounters = _load_synthea_tables(
        data_dir=data_dir, zip_path=zip_path, download=download
    )
    if not raw_patients:
        raise FileNotFoundError("Synthea patients.csv is missing or empty")

    conds_by_pat: dict[str, list[str]] = collections.defaultdict(list)
    for row in raw_conditions:
        desc = (row.get("DESCRIPTION") or "").strip()
        if desc:
            conds_by_pat[row["PATIENT"]].append(desc)

    enc_by_pat: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    for row in raw_encounters:
        enc_by_pat[row["PATIENT"]].append(row)

    living = [p for p in raw_patients if not (p.get("DEATHDATE") or "").strip()][:limit]

    engine = make_engine(db_url or database_url())
    counts: dict[str, Any] = {
        "skipped": False,
        "patients": 0,
        "confirmed_bookings": 0,
        "inbox_requests": 0,
        "lab_tests": 0,
        "camp_referrals": 0,
    }

    with Session(engine) as s:
        # Idempotency guard: skip if Synthea import audit entry is already recorded.
        already_imported = s.scalars(
            select(m.AuditLog).where(
                m.AuditLog.entity == "synthea_sample_data",
                m.AuditLog.action == "import",
            )
        ).first()
        if already_imported is not None:
            counts["skipped"] = True
            engine.dispose()
            return counts

        existing_phones = set(s.scalars(select(m.Patient.phone)).all())

        now = datetime.now(UTC)
        clinics = {c.code: c for c in s.scalars(select(m.Clinic)).all()}

        # Ensure lab test catalog codes exist (status tracking only; never values).
        for code, name, hours in (
            ("HBA1C", "HbA1c", 24),
            ("FBC", "Full blood count", 4),
            ("UECS", "Urea, electrolytes, creatinine", 6),
            ("CULTURE", "Blood / urine culture", 48),
        ):
            if s.get(m.TestCatalog, code) is None:
                s.add(m.TestCatalog(code=code, name=name, ready_within_hours=hours))
        s.flush()

        # Ensure a camp exists for chronic-care outreach referrals.
        camp = s.scalars(select(m.Camp).order_by(m.Camp.id)).first()
        if camp is None:
            camp = m.Camp(
                id=1,
                name="Nairobi Diabetes & Hypertension Camp",
                held_on=date(2026, 11, 20),
                location="Eastleigh",
            )
            s.add(camp)
            s.flush()

        imported: list[tuple[m.Patient, str, list[str], list[dict[str, str]]]] = []
        phone_seq = 1
        for row in living:
            pid = row["Id"]
            conds = conds_by_pat.get(pid, [])
            clinic_code = _clinic_for_conditions(conds)
            phone = _synthetic_phone(phone_seq)
            while phone in existing_phones:
                phone_seq += 1
                phone = _synthetic_phone(phone_seq)
            existing_phones.add(phone)
            phone_seq += 1
            patient = m.Patient(
                full_name=_clean_name(row.get("FIRST", ""), row.get("LAST", "")),
                phone=phone,
                dob=_parse_dob(row.get("BIRTHDATE")),
                language="en",
            )
            s.add(patient)
            imported.append((patient, clinic_code, conds, enc_by_pat.get(pid, [])))
        s.flush()
        counts["patients"] = len(imported)

        # 1. Confirmed bookings across clinics (so Booked check-in has rich records per clinic).
        booked_clinics: set[str] = set()
        for patient, clinic_code, conds, encs in imported:
            if clinic_code in booked_clinics or clinic_code not in clinics:
                continue
            free_slot = s.scalars(
                select(m.Slot)
                .where(m.Slot.clinic_id == clinics[clinic_code].id, m.Slot.is_booked.is_(False))
                .order_by(m.Slot.start_at)
            ).first()
            if free_slot is None:
                continue
            reason = (
                (encs[-1].get("REASONDESCRIPTION") or encs[-1].get("DESCRIPTION"))
                if encs else (conds[0] if conds else f"{clinic_code} follow-up")
            )
            s.add(m.BookingRequest(
                patient_id=patient.id,
                channel=m.Channel.WEB,
                from_phone=patient.phone,
                raw_text=f"Follow-up request: {reason}",
                parsed_json={
                    "patient_name": patient.full_name,
                    "phone": patient.phone,
                    "language": "en",
                    "service": clinic_code,
                    "preferred_date": None,
                    "preferred_time_window": "morning",
                    "is_returning_patient": True,
                    "reason_summary": reason,
                    "urgency_hint": "none",
                    "field_confidence": {},
                    "missing_fields": [],
                },
                confidence=0.92,
                status=m.RequestStatus.CONFIRMED,
                slot_id=free_slot.id,
                created_at=now - timedelta(hours=3),
                updated_at=now - timedelta(hours=2),
                confirmed_at=now - timedelta(hours=2),
            ))
            booked_clinics.add(clinic_code)
            counts["confirmed_bookings"] += 1

        # 2. Two realistic unconfirmed inbox requests (drafted for staff review — staff decide).
        inbox_candidates = [item for item in imported if item[1] in ("HTN", "ANC")][2:4]
        for offset, (patient, clinic_code, conds, encs) in enumerate(inbox_candidates):
            reason = (
                (encs[-1].get("REASONDESCRIPTION") or encs[-1].get("DESCRIPTION"))
                if encs else (conds[0] if conds else f"{clinic_code} visit")
            )
            s.add(m.BookingRequest(
                patient_id=patient.id,
                channel=m.Channel.SMS,
                from_phone=patient.phone,
                raw_text=f"Hello, I need a {clinic_code} appointment for {reason}. - {patient.full_name}",
                parsed_json={
                    "patient_name": patient.full_name,
                    "phone": patient.phone,
                    "language": "en",
                    "service": clinic_code,
                    "preferred_date": None,
                    "preferred_time_window": "morning",
                    "is_returning_patient": True,
                    "reason_summary": reason,
                    "urgency_hint": "none",
                    "field_confidence": {"service": 0.9, "patient_name": 0.95},
                    "missing_fields": ["preferred_date"],
                },
                confidence=0.88,
                status=m.RequestStatus.DRAFTED,
                created_at=now - timedelta(minutes=35 + offset * 20),
                updated_at=now - timedelta(minutes=35 + offset * 20),
            ))
            counts["inbox_requests"] += 1

        # 3. Lab test status tracking (NO VALUES EVER — status & timestamps only).
        test_specs = (
            ("DIAB", "HBA1C", m.LabStage.PROCESSING, 28),
            ("HTN", "UECS", m.LabStage.RECEIVED_IN_LAB, 8),
            ("ANC", "FBC", m.LabStage.READY, 3),
            ("GOPD", "CULTURE", m.LabStage.SAMPLE_COLLECTED, 10),
        )
        for target_clinic, test_code, stage, hours_ago in test_specs:
            match = next((p for p, c, _, _ in imported if c == target_clinic), None)
            if match is None:
                continue
            ordered_at = now - timedelta(hours=hours_ago)
            lt = m.LabTest(
                patient_id=match.id,
                test_code=test_code,
                ordered_at=ordered_at,
                current_stage=stage,
            )
            s.add(lt)
            s.flush()
            s.add(m.TestEvent(lab_test_id=lt.id, stage=stage, at=ordered_at + timedelta(hours=1)))
            counts["lab_tests"] += 1

        # 4. Camp referrals for Synthea chronic-care patients (diabetes / hypertension).
        chronic = [item for item in imported if item[1] in ("DIAB", "HTN")][:8]
        stages = (
            m.ReferralStage.NOT_CALLED,
            m.ReferralStage.NOT_CALLED,
            m.ReferralStage.NO_ANSWER,
            m.ReferralStage.SMS_REMINDER,
        )
        for i, (patient, clinic_code, conds, _) in enumerate(chronic):
            risk = m.RiskLevel.HIGH if clinic_code == "DIAB" and i < 3 else (
                m.RiskLevel.MEDIUM if clinic_code in ("DIAB", "HTN") else m.RiskLevel.LOW
            )
            stage = stages[i % len(stages)]
            s.add(m.CampReferral(
                camp_id=camp.id,
                patient_id=patient.id,
                name=patient.full_name,
                phone=patient.phone,
                readings={"clinic_hint": clinic_code, "source": "synthea"},
                risk_level=risk,
                stage=stage,
                attempts=1 if stage == m.ReferralStage.NO_ANSWER else 0,
            ))
            counts["camp_referrals"] += 1

        # 5. Audit entry for the import.
        s.add(m.AuditLog(
            staff_id=None,
            action="import",
            entity="synthea_sample_data",
            entity_id=None,
            details={"source": "MITRE Synthea", "counts": counts},
            at=now,
        ))
        s.commit()

    engine.dispose()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Import MITRE Synthea synthetic records into Seva Desk.")
    parser.add_argument("--database-url", default=None, help="Target SQLite URL (defaults to app settings).")
    parser.add_argument("--dir", type=Path, default=None, help="Directory with Synthea CSV files.")
    parser.add_argument("--zip", type=Path, default=None, help="Synthea CSV zip archive.")
    parser.add_argument("--download", action="store_true", help="Download latest Synthea 100-patient CSV zip.")
    parser.add_argument("--limit", type=int, default=30, help="Maximum living patients to import.")
    args = parser.parse_args()

    res = import_synthea(
        args.database_url,
        data_dir=args.dir,
        zip_path=args.zip,
        download=args.download,
        limit=args.limit,
    )
    if res["skipped"]:
        print("Synthea sample data already imported; skipping.")
    else:
        print(
            f"Synthea sample data imported: {res['patients']} patients, "
            f"{res['confirmed_bookings']} confirmed bookings, "
            f"{res['inbox_requests']} inbox requests, "
            f"{res['lab_tests']} lab test statuses (no values), "
            f"{res['camp_referrals']} camp referrals."
        )


if __name__ == "__main__":
    main()
