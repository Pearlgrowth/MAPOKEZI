"""One date/time source for synthetic flows; production keeps the real clock."""
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from .config import get_settings


def now_utc() -> datetime:
    settings = get_settings()
    if settings.demo_mode:
        try:
            hour, minute = (int(part) for part in settings.demo_time.split(":", 1))
            local = datetime.combine(settings.demo_date, time(hour, minute),
                                     tzinfo=ZoneInfo(settings.timezone))
        except (ValueError, TypeError):
            raise ValueError("DEMO_TIME must be HH:MM")
        return local.astimezone(UTC)
    return datetime.now(UTC)
