from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..db import engine
from ..schemas import HealthOut

router = APIRouter(tags=["system"])


@router.get("/live")
def liveness():
    return {"status": "alive"}


@router.get("/health", response_model=HealthOut)
def health():
    settings = get_settings()
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1").scalar_one()
        available = True
    except Exception:
        available = False
    if not available:
        raise HTTPException(503, detail=HealthOut(
            status="degraded", database="unavailable",
            claude="enabled" if settings.claude_enabled else "disabled",
            sms="enabled" if settings.sms_enabled else "disabled",
            demo_mode=settings.demo_mode).model_dump())
    return HealthOut(status="ok", database="available",
                     claude="enabled" if settings.claude_enabled else "disabled",
                     sms="enabled" if settings.sms_enabled else "disabled",
                     demo_mode=settings.demo_mode)
