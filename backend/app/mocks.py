"""Fictional mock data returned by the skeleton routers until real queries exist.
Every name and number here is invented. Delete this file once all routers hit the DB.
"""
from datetime import datetime, timedelta

_now = datetime.now()

REQUESTS = [
    {
        "id": 1, "channel": "simulated",
        "raw_text": "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, ni Wanjiru 0712 345 678",
        "status": "drafted", "priority": "normal", "age_minutes": 47, "sla_colour": "green",
        "created_at": _now - timedelta(minutes=47),
        "parsed": {
            "patient_name": "Wanjiru", "phone": "+254712345678", "language": "sw",
            "service": "DIAB", "preferred_date": "2026-12-01", "preferred_time_window": "morning",
            "is_returning_patient": None, "reason_summary": "Wants to see the diabetes doctor",
            "urgency_hint": "none",
            "field_confidence": {"patient_name": 0.7, "phone": 0.99, "service": 0.93, "preferred_date": 0.9},
            "missing_fields": ["surname", "is_returning_patient"],
        },
    },
    {
        "id": 2, "channel": "sms",
        "raw_text": "Mama yangu ana maumivu ya kifua tangu asubuhi",
        "status": "urgent", "priority": "urgent", "age_minutes": 3, "sla_colour": "green",
        "created_at": _now - timedelta(minutes=3), "parsed": None,
    },
]

SLOTS = [
    {"id": 101, "clinic": "DIAB", "doctor": "Dr. Achieng (fictional)",
     "start_at": datetime(2026, 12, 1, 8, 30), "end_at": datetime(2026, 12, 1, 8, 50)},
    {"id": 102, "clinic": "DIAB", "doctor": "Dr. Achieng (fictional)",
     "start_at": datetime(2026, 12, 1, 9, 0), "end_at": datetime(2026, 12, 1, 9, 20)},
]

TICKETS = [
    {"id": 7, "display_code": "D007", "lane": "DIAB", "kind": "booked", "priority": "normal",
     "status": "waiting", "position": 1, "wait_estimate_minutes": 6, "counter": None},
    {"id": 15, "display_code": "A015", "lane": "GOPD", "kind": "walk_in", "priority": "normal",
     "status": "waiting", "position": 1, "wait_estimate_minutes": 12, "counter": None},
]
