from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import authenticate, issue_token
from ..db import get_session
from ..schemas import LoginIn, LoginOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_session)) -> LoginOut:
    staff = authenticate(db, body.pin)
    if staff is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid PIN")
    write_audit(db, staff_id=staff.id, action="login", entity="staff", entity_id=staff.id)
    return LoginOut(token=issue_token(staff), role=str(staff.role), name=staff.name)
