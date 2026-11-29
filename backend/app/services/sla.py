"""SLA timers. Owner: Evans. Thresholds in config/sla.yaml (amber 60, red 120 min)."""
from typing import Literal


def sla_colour(age_minutes: int) -> Literal["green", "amber", "red"]:
    from ..config import load_rules

    if isinstance(age_minutes, bool) or age_minutes < 0:
        raise ValueError("age_minutes must be non-negative")
    rules = load_rules("sla")
    amber = int(rules.get("amber_minutes", 60))
    red = int(rules.get("red_minutes", 120))
    if amber < 1 or red <= amber:
        raise ValueError("SLA rules require 0 < amber_minutes < red_minutes")
    if age_minutes >= red:
        return "red"
    if age_minutes >= amber:
        return "amber"
    return "green"
