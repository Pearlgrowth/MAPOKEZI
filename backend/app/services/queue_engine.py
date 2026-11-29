"""Pure production queue ordering and wait estimates, shared by API and replay."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Mapping


def _timestamp(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime):
        raise ValueError("queue timestamps must be datetimes or numeric minutes")
    return value.timestamp()


def _oldest(rows: list[Mapping[str, Any]], key: str) -> Mapping[str, Any]:
    def value(row: Mapping[str, Any]) -> Any:
        if key in row:
            return row[key]
        if key == "arrival_at":
            return row.get("issued_at", row.get("_arrival_minute"))
        return row.get("_slot_minute")
    return min(rows, key=lambda row: (_timestamp(value(row)), str(row.get("id", ""))))


def choose_next(waiting: list[dict], calls_since_walk_in: int, now,
                walk_in_every_nth_call: int = 3,
                booked_grace_minutes: int = 15) -> dict | None:
    """Select one callable ticket.

    Early bookings beyond the grace window wait behind other classes, but are a
    final arrival-order fallback so they can never become permanently uncallable.
    Late bookings get an explicit fallback before ordinary walk-ins.
    """
    if not waiting:
        return None
    nth = int(walk_in_every_nth_call)
    grace = int(booked_grace_minutes)
    if nth < 1 or grace < 0 or calls_since_walk_in < 0:
        raise ValueError("invalid queue policy configuration")
    now_value = _timestamp(now)
    grace_units = grace if isinstance(now, (int, float)) else grace * 60
    urgent = [r for r in waiting if r.get("priority") == "urgent" and r.get("status", "waiting") == "waiting"]
    if urgent:
        return dict(_oldest(urgent, "arrival_at"))

    walkins = [r for r in waiting if r.get("kind") in ("walk_in", "walk-in") and r.get("status", "waiting") == "waiting"]
    if walkins and (calls_since_walk_in + 1) % nth == 0:
        return dict(_oldest(walkins, "arrival_at"))

    priority = [r for r in waiting if r.get("priority") in ("priority", "check") and r.get("status", "waiting") == "waiting"]
    if priority:
        return dict(_oldest(priority, "arrival_at"))

    booked = [r for r in waiting if r.get("kind") == "booked" and r.get("status", "waiting") == "waiting"]
    eligible = [r for r in booked if now_value - grace_units <= _timestamp(r.get("slot_at", r.get("slot_time", r.get("_slot_minute")))) <= now_value + grace_units]
    if eligible:
        return dict(min(eligible, key=lambda r: (_timestamp(r.get("slot_at", r.get("slot_time", r.get("_slot_minute")))), _timestamp(r.get("arrival_at", r.get("issued_at", r.get("_arrival_minute")))), str(r.get("id", "")))))

    late = [r for r in booked if _timestamp(r.get("slot_at", r.get("slot_time", r.get("_slot_minute")))) < now_value - grace_units]
    if late:
        return dict(_oldest(late, "arrival_at"))
    if walkins:
        return dict(_oldest(walkins, "arrival_at"))

    remaining = [r for r in booked if r not in eligible]
    return dict(_oldest(remaining, "arrival_at")) if remaining else None


def wait_estimate(position: int, median_service_minutes: float, open_counters: int) -> int:
    if isinstance(position, bool) or position < 0:
        raise ValueError("position must be a non-negative integer")
    if not math.isfinite(float(median_service_minutes)) or median_service_minutes < 0:
        raise ValueError("median service time must be finite and non-negative")
    if isinstance(open_counters, bool) or open_counters <= 0:
        raise ValueError("at least one counter must be open")
    return math.ceil(position * float(median_service_minutes) / open_counters)
