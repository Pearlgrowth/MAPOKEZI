from fastapi import APIRouter

from ..schemas import LoginIn, LoginOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn):
    # TODO(phidel): look up staff by hashed PIN; return a real signed token.
    roles = {"1111": "reception", "2222": "counter", "3333": "nurse", "4444": "lab", "5555": "admin"}
    role = roles.get(body.pin, "reception")
    return LoginOut(token="mock-token", role=role, name=f"Demo {role}")
