"""Claude request parser. Owner: Evans. Spec: README 14.2-14.4.

Contract: parse_request(text, today) -> dict matching schemas.ParsedFields, or None when
Claude is disabled/unreachable (caller sets status needs_manual).
Rules: send ONLY the message text and today's date. Never database records.
Use forced tool use (tool_choice) so output is always JSON.
"""
from datetime import date

CLINICS = ["GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"]


def parse_request(text: str, today: date) -> dict | None:
    # TODO(evans): implement per README 14.3 (reference code is there).
    return None


def parse_request_regex(text: str, today: date) -> dict:
    """Regex-only baseline for eval/run_eval.py comparison.
    TODO(evans): phone, clinic keywords, day names, kesho/leo/asubuhi/mchana."""
    raise NotImplementedError
