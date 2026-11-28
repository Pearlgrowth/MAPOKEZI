"""Africa's Talking inbound SMS. Owner: Phidel."""
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/webhooks", tags=["sms"])


@router.post("/sms")
def inbound_sms():
    # TODO(phidel): accept form fields from AT (from, to, text, date, id) only; rate-limit;
    #   then same pipeline as POST /requests with channel=sms.
    raise HTTPException(501, "TODO(phidel): inbound SMS webhook")
