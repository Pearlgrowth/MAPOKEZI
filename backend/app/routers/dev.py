"""Demo-only endpoints. Disabled unless DEMO_MODE=true."""
from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..schemas import SimulateSmsIn

router = APIRouter(prefix="/dev", tags=["dev"])


@router.post("/simulate-sms", status_code=201)
def simulate_sms(body: SimulateSmsIn):
    if not get_settings().demo_mode:
        raise HTTPException(404)
    # TODO(phidel): same pipeline as inbound SMS with channel=simulated.
    raise HTTPException(501, "TODO(phidel): simulate SMS")
