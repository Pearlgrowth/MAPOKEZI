"""Check-in queue. Owner: Phidel (routes) + Evans (services.queue_engine)."""
from fastapi import APIRouter, HTTPException

from .. import mocks
from ..schemas import CheckinIn, PriorityIn, TicketOut

router = APIRouter(prefix="/queue", tags=["queue"])

# TODO(phidel): every action below writes an audit entry and broadcasts via ws.hub.


@router.post("/checkin", response_model=TicketOut, status_code=201)
def checkin(body: CheckinIn):
    raise HTTPException(501, "TODO(phidel): issue ticket (lane prefix + daily number)")


@router.get("/{lane}", response_model=list[TicketOut])
def waiting_list(lane: str):
    return [t for t in mocks.TICKETS if t["lane"] == lane]


@router.post("/counters/{counter_id}/call-next", response_model=TicketOut | None)
def call_next(counter_id: int):
    raise HTTPException(501, "TODO(phidel): queue_engine.choose_next")


@router.post("/tickets/{ticket_id}/recall", response_model=TicketOut)
def recall(ticket_id: int):
    raise HTTPException(501, "TODO(phidel): recall (max_recalls -> no_show)")


@router.post("/tickets/{ticket_id}/skip", response_model=TicketOut)
def skip(ticket_id: int):
    raise HTTPException(501, "TODO(phidel): skip, back to waiting")


@router.post("/tickets/{ticket_id}/start", response_model=TicketOut)
def start(ticket_id: int):
    raise HTTPException(501, "TODO(phidel): serving")


@router.post("/tickets/{ticket_id}/done", response_model=TicketOut)
def done(ticket_id: int):
    raise HTTPException(501, "TODO(phidel): done, record service time")


@router.patch("/tickets/{ticket_id}/priority", response_model=TicketOut)
def set_priority(ticket_id: int, body: PriorityIn):
    raise HTTPException(501, "TODO(phidel): staff set priority/urgent")
