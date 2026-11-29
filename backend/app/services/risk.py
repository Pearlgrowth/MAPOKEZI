"""Camp referral risk ranking (README 10). STRETCH.

Maps screening readings to high/medium/low using hospital-set thresholds in
config/risk.yaml. These are PLACEHOLDERS for the demo; real values are set by the
hospital's clinicians. The tool only orders a call list — it never diagnoses.
"""
from __future__ import annotations

from typing import Any

_ORDER = {"high": 3, "medium": 2, "low": 1}


def compute(readings: dict[str, Any] | None, rules: dict[str, Any]) -> str | None:
    """Overall risk = the highest band any reading falls into, or None if unknown."""
    if not readings or not rules:
        return None
    best: str | None = None
    for metric, bands in rules.items():
        value = readings.get(metric)
        if value is None or not isinstance(bands, dict):
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            continue
        level = None
        if "high" in bands and value >= bands["high"]:
            level = "high"
        elif "medium" in bands and value >= bands["medium"]:
            level = "medium"
        elif "low" in bands and value >= bands.get("low", float("-inf")):
            level = "low"
        if level and (best is None or _ORDER[level] > _ORDER[best]):
            best = level
    return best
