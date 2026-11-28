"""SLA timers. Owner: Evans. Thresholds in config/sla.yaml (amber 60, red 120 min)."""
from typing import Literal


def sla_colour(age_minutes: int) -> Literal["green", "amber", "red"]:
    # TODO(evans): read thresholds via load_rules("sla"), never hard-code.
    raise NotImplementedError
