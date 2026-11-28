"""Booking inbox. Owner: Phidel (routes) + Evans (parser/danger/sla services)."""
from fastapi import APIRouter, HTTPException

from .. import mocks
from ..schemas import (ConfirmIn, DeclineIn, RequestCreate, RequestDetail, RequestPatch,
                       RequestSummary)

router = APIRouter(prefix="/requests", tags=["inbox"])


def _find(request_id: int) -> dict:
    for r in mocks.REQUESTS:
        if r["id"] == request_id:
            return r
    raise HTTPException(404, "request not found")


@router.get("", response_model=list[RequestSummary])
def list_requests(status: str | None = None, priority: str | None = None):
    # TODO(phidel): query DB (v_inbox), urgent/check pinned first, filters, sla via services.sla
    return mocks.REQUESTS


@router.post("", response_model=RequestDetail, status_code=201)
def create_request(body: RequestCreate):
    # TODO(phidel): save raw -> danger.scan -> parser.parse_request (None => needs_manual) -> audit
    raise HTTPException(501, "TODO(phidel): create request")


@router.get("/{request_id}", response_model=RequestDetail)
def get_request(request_id: int):
    return _find(request_id)


@router.patch("/{request_id}", response_model=RequestDetail)
def patch_request(request_id: int, body: RequestPatch):
    # TODO(phidel): staff edit parsed fields + audit (before/after)
    raise HTTPException(501, "TODO(phidel): edit request")


@router.post("/{request_id}/reparse", response_model=RequestDetail)
def reparse(request_id: int):
    raise HTTPException(501, "TODO(phidel): re-run parser")


@router.post("/{request_id}/confirm", response_model=RequestDetail)
def confirm(request_id: int, body: ConfirmIn):
    # TODO(phidel): staff action only. Book slot (block double booking), status confirmed,
    #   audit, send confirmation SMS in patient's language.
    raise HTTPException(501, "TODO(phidel): confirm booking")


@router.post("/{request_id}/decline", response_model=RequestDetail)
def decline(request_id: int, body: DeclineIn):
    raise HTTPException(501, "TODO(phidel): decline + audit")
