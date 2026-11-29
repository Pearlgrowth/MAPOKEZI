"""SLA timers. Owner: Evans. README 7.1 #5.

Every open request shows its age: green, then amber after `amber_after_minutes`,
red after `red_after_minutes`. Thresholds live in config/sla.yaml, never in code.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Literal

from backend.app.config import load_rules

SlaColour = Literal["green", "amber", "red"]


def thresholds(cfg: Mapping[str, Any] | None = None) -> tuple[int, int]:
    """(amber, red) minutes from config/sla.yaml, validated."""
    c = load_rules("sla") if cfg is None else cfg
    try:
        amber = int(c["amber_after_minutes"])
        red = int(c["red_after_minutes"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("config/sla.yaml needs integer amber_after_minutes and red_after_minutes") from exc
    if not 0 < amber < red:
        raise ValueError("config/sla.yaml: need 0 < amber_after_minutes < red_after_minutes")
    return amber, red


def sla_colour(age_minutes: float, cfg: Mapping[str, Any] | None = None) -> SlaColour:
    amber, red = thresholds(cfg)
    if age_minutes >= red:
        return "red"
    if age_minutes >= amber:
        return "amber"
    return "green"


def age_minutes(created_at: datetime, now: datetime | None = None) -> int:
    """Whole minutes since created_at (aware datetimes; never negative)."""
    now = now or datetime.now(UTC)
    if created_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("use timezone-aware datetimes")
    return max(0, int((now - created_at).total_seconds() // 60))
