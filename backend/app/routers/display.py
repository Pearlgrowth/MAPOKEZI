"""Public waiting-room board. Ticket codes ONLY - never names or phones."""
from fastapi import APIRouter

from .. import mocks
from ..schemas import DisplayOut

router = APIRouter(tags=["display"])


@router.get("/display", response_model=DisplayOut)
def display():
    # TODO(phidel): real data; keep the response free of any patient fields.
    return DisplayOut(
        now_serving=[{"code": "D006", "counter": "Room 3"}],
        next_up=[t["display_code"] for t in mocks.TICKETS],
    )
