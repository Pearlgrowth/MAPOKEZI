from fastapi import APIRouter

from ..schemas import DashboardOut

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard():
    # TODO(phidel): from v_queue_metrics + inbox stats (Solomon's views).
    return DashboardOut(waiting_requests=2, median_minutes_to_confirm=None, dropped_requests=0,
                        median_wait_minutes=None, served_per_hour=None)
