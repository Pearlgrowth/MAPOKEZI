from datetime import datetime

from fastapi import APIRouter, Query

from .. import mocks
from ..schemas import SlotOut

router = APIRouter(prefix="/slots", tags=["inbox"])


@router.get("", response_model=list[SlotOut])
def free_slots(clinic: str | None = None, from_: datetime | None = Query(None, alias="from"), to: datetime | None = None):
    # TODO(phidel): free slots for clinic, closest to patient preference first.
    return [s for s in mocks.SLOTS if clinic is None or s["clinic"] == clinic]
