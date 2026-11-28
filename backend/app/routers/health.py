from fastapi import APIRouter

from ..config import get_settings
from ..schemas import HealthOut

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthOut)
def health():
    s = get_settings()
    # TODO(phidel): actually probe Claude and AT reachability (short timeout).
    return HealthOut(status="ok",
                     claude="enabled" if s.claude_enabled else "disabled",
                     sms="enabled" if s.sms_enabled else "disabled",
                     demo_mode=s.demo_mode)
