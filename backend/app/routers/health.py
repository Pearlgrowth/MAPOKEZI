"""Liveness + Claude/SMS readiness (README 13). No auth: used by monitoring.

Reports config-level readiness without making network calls (the demo must not
depend on the venue Wi-Fi): a feature is 'unreachable' when it is enabled but has
no key to reach its provider, 'disabled' when switched off, else 'enabled'.
"""
from fastapi import APIRouter

from ..config import get_settings
from ..schemas import HealthOut

router = APIRouter(tags=["system"])


def _readiness(enabled: bool, has_key: bool) -> str:
    if not enabled:
        return "disabled"
    return "enabled" if has_key else "unreachable"


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    s = get_settings()
    return HealthOut(
        status="ok",
        claude=_readiness(s.claude_enabled, bool(s.anthropic_api_key)),  # type: ignore[arg-type]
        sms=_readiness(s.sms_enabled, bool(s.at_api_key)),  # type: ignore[arg-type]
        demo_mode=s.demo_mode,
    )
