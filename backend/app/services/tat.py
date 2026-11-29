"""Turnaround flags for result status (README 9). STRETCH.

Pure and config-driven (config/turnaround.yaml). Works on timings only — it never
sees or stores a result value. 'missing' = sample collected but not received in lab
within the limit (may be lost); 'overdue' = not ready and past the expected turnaround.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

Flag = Literal["ok", "overdue", "missing"]


def _hours(now: datetime, then: datetime) -> float:
    return (now - then).total_seconds() / 3600


def compute_flag(
    *,
    current_stage: str,
    ordered_at: datetime,
    sample_collected_at: datetime | None,
    now: datetime,
    test_code: str,
    rules: dict[str, Any],
) -> Flag:
    if current_stage == "ready":
        return "ok"
    defaults = rules.get("defaults") or {}
    tests = rules.get("tests") or {}

    recv_limit = defaults.get("sample_collected_to_received_hours", 4)
    if (
        current_stage == "sample_collected"
        and sample_collected_at is not None
        and _hours(now, sample_collected_at) > recv_limit
    ):
        return "missing"

    ready_hours = (tests.get(test_code) or {}).get("ready_within_hours")
    if ready_hours is not None and _hours(now, ordered_at) > ready_hours:
        return "overdue"
    return "ok"
