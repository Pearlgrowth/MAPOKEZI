"""Request parsing with a strict, offline deterministic fallback.

The language model receives only the submitted message and the supplied date.
It drafts administrative fields; it never diagnoses or gives medical advice.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date, timedelta

CLINICS = ["GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"]
PROMPT_TEMPLATE = "Today's date is {today}.\nMessage: {text}"

_TOOL = {
    "name": "parsed_fields",
    "description": "Extract a booking request draft. Do not diagnose or advise.",
    "input_schema": {
        "type": "object", "additionalProperties": False,
        "properties": {
            "patient_name": {"type": ["string", "null"]},
            "phone": {"type": ["string", "null"]},
            "language": {"type": "string", "enum": ["en", "sw", "mixed"]},
            "service": {"type": ["string", "null"], "enum": CLINICS + [None]},
            "preferred_date": {"type": ["string", "null"]},
            "preferred_time_window": {"type": ["string", "null"], "enum": ["morning", "afternoon", "evening", None]},
            "is_returning_patient": {"type": ["boolean", "null"]},
            "reason_summary": {"type": "string"},
            "urgency_hint": {"type": "string", "enum": ["none", "possible", "likely"]},
            "field_confidence": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1}},
            "missing_fields": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["patient_name", "phone", "language", "service", "preferred_date",
                     "preferred_time_window", "is_returning_patient", "reason_summary",
                     "urgency_hint", "field_confidence", "missing_fields"],
    },
}


def _validated(value: object) -> dict | None:
    from ..schemas import ParsedFields

    try:
        model = ParsedFields.model_validate(value) if hasattr(ParsedFields, "model_validate") else ParsedFields.parse_obj(value)
        return model.model_dump() if hasattr(model, "model_dump") else model.dict()
    except Exception:
        return None


def parse_request(text: str, today: date) -> dict | None:
    """Call Claude with bounded time/retries; return None for manual fallback."""
    from ..config import get_settings

    settings = get_settings()
    if not settings.claude_enabled or not settings.anthropic_api_key:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=8.0, max_retries=1)
        response = client.messages.create(
            model=settings.anthropic_model or "claude-haiku-5-5",
            max_tokens=700,
            tools=[_TOOL],
            tool_choice={"type": "tool", "name": "parsed_fields"},
            messages=[{"role": "user", "content": PROMPT_TEMPLATE.format(today=today.isoformat(), text=text)}],
        )
        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == "parsed_fields":
                return _validated(block.input)
    except Exception:
        # No message contents, identifiers, key material or exception text in logs.
        return None
    return None


def prompt_sha256() -> str:
    payload = PROMPT_TEMPLATE + json.dumps(_TOOL, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _next_weekday(today: date, weekday: int) -> date:
    delta = (weekday - today.weekday()) % 7
    return today + timedelta(days=delta)


def parse_request_regex(text: str, today: date) -> dict:
    """Offline baseline for common Kenyan booking phrases; uncertain fields stay null."""
    from ..phone import try_normalise_phone

    lower = text.lower()
    for swahili, english in {"januari": "january", "februari": "february", "mach": "march",
                            "aprili": "april", "mei": "may", "juni": "june",
                            "julai": "july", "agosti": "august", "septemba": "september",
                            "oktoba": "october", "novemba": "november", "desemba": "december"}.items():
        lower = re.sub(rf"\b{swahili}\b", english, lower)
    phone_match = re.search(r"(?:\+?254|0)?[\s().-]*[17](?:[\s().-]*\d){8}", text)
    phone = try_normalise_phone(phone_match.group(0)) if phone_match else None

    service = None
    service_terms = {
        "DIAB": ("diabetes", "diabetic", "sukari"),
        "HTN": ("blood pressure", "hypertension", "presha"),
        "ANC": ("antenatal", "pregnan", "maternity", "wajawazito"),
        "PAED": ("children's clinic", "child clinic", "paediatric", "pediatric", "watoto"),
        "DENTAL": ("dental", "tooth", "teeth", "meno"),
        "EYE": ("eye clinic", "eyes", "macho"),
        "GOPD": ("general outpatient", "gopd", "outpatient"),
    }
    for code, terms in service_terms.items():
        if any(term in lower for term in terms):
            service = code
            break

    preferred_date = None
    if re.search(r"\b(leo|today)\b", lower):
        preferred_date = today.isoformat()
    elif re.search(r"\b(kesho|tomorrow)\b", lower):
        preferred_date = (today + timedelta(days=1)).isoformat()
    else:
        m = re.search(r"\b(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(\d{4}))?\b", lower)
        if m:
            month = next(i for i in range(1, 13) if lower[m.start(2):m.end(2)].startswith(calendar.month_name[i][:3].lower()))
            year = int(m.group(3)) if m.group(3) else today.year
            try:
                candidate = date(year, month, int(m.group(1)))
                if not m.group(3) and candidate < today:
                    candidate = candidate.replace(year=year + 1)
                preferred_date = candidate.isoformat()
            except ValueError:
                pass
        if preferred_date is None:
            weekdays = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
                        "friday": 4, "saturday": 5, "sunday": 6}
            for name, weekday in weekdays.items():
                if re.search(rf"\b{ name }\b", lower):
                    preferred_date = _next_weekday(today, weekday).isoformat()
                    break

    window = None
    if re.search(r"\b(asubuhi|morning|a\.m\.)\b", lower):
        window = "morning"
    elif re.search(r"\b(mchana|afternoon|p\.m\.)\b", lower):
        window = "afternoon"
    elif re.search(r"\b(evening|jioni)\b", lower):
        window = "evening"

    name = None
    nm = re.search(r"\b(?:my name is|i am|i'm|naitwa|ni)\s+([A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)?)", text)
    if nm:
        name = nm.group(1).strip()
    if name and phone_match and text.find(name) > phone_match.start():
        name = None

    language = "sw" if re.search(r"\b(habari|nataka|tafadhali|naitwa|kesho|asubuhi|sukari)\b", lower) else "en"
    if language == "sw" and re.search(r"\b(please|appointment|clinic|my name)\b", lower):
        language = "mixed"
    returning = True if re.search(r"\b(returning|been here before|seen here before)\b", lower) else None
    if re.search(r"\b(new patient|first visit|first time)\b", lower):
        returning = False
    values = {"patient_name": name, "phone": phone, "language": language, "service": service,
              "preferred_date": preferred_date, "preferred_time_window": window,
              "is_returning_patient": returning}
    confidence = {key: (0.85 if value is not None else 0.0) for key, value in values.items()}
    missing = [key for key, value in values.items() if value is None]
    reason = f"Wants a {service} clinic appointment" if service else "Wants a clinic appointment"
    return {**values, "reason_summary": reason, "urgency_hint": "none",
            "field_confidence": confidence, "missing_fields": missing}
