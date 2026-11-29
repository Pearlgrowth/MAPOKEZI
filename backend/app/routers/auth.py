from fastapi import APIRouter, Depends, HTTPException
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import issue_token
from ..db import get_session
from ..models import Staff
from ..schemas import LoginIn, LoginOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_session)):
    context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    staff = next((row for row in db.scalars(select(Staff).where(Staff.is_active.is_(True)))
                  if context.verify(body.pin, row.pin_hash)), None)
    if staff is None:
        raise HTTPException(401, "Invalid PIN")
    return LoginOut(token=issue_token(staff), role=str(staff.role), name=staff.name)
